#!/usr/bin/env python3
"""Keyboard widget bridge: evdev → key positions → WebSocket on 127.0.0.1:8765.

Usage: python -m obs_zmk_widget.bridge [--config FILE] [--check]     (default: config.toml next to this script)

It also serves the pages: the widget at http://127.0.0.1:8765/, the theme editor at /editor.
Key presses are only sent to connected widgets; they are never logged or stored.
"""

import argparse
import asyncio
import glob
import json
import logging
import os
import sys
from pathlib import Path

import evdev
from evdev import ecodes
from websockets.asyncio.server import broadcast, serve
from websockets.exceptions import ConnectionClosed

from . import keymap
from .keymap import LayoutError
from .tracker import KeyTracker

HOST, PORT = '127.0.0.1', 8765
# Pages opened from disk in OBS and programs without an Origin header. Apart from these only the pages
# served here may connect, otherwise any web site open in a browser could read the keystrokes. Browsers
# send "null" for a page opened from disk, but a web site can send it too, from a sandboxed frame.
LOCAL_ORIGINS = ('file://', 'http://absolute', 'https://absolute', None)

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / 'web'
PAGES = {
    '/': (WEB / 'obs-widget.html', 'text/html'),
    '/editor': (WEB / 'theme-editor.html', 'text/html'),
    '/keyboard.js': (WEB / 'keyboard.js', 'text/javascript'),
    '/keyboard.css': (WEB / 'keyboard.css', 'text/css'),
}

RESCAN_S = 3.0          # look for new input devices
RELOAD_S = 1.0          # look for changed layout files
LAYER_LINGER_S = 0.8    # keep showing a momentary layer after its last key is released
MOVE_HOLD_S = 0.12      # a pointer or wheel key counts as released after this pause
THEME_SAVE_S = 0.5      # write the theme after this pause, a dragged color changes it many times

ZMK_USB_ID = (0x1D50, 0x615E)  # default of ZMK for both USB and Bluetooth
CACHE = Path(os.environ.get('XDG_CACHE_HOME') or Path.home() / '.cache') / 'obs-zmk-widget/last-good.json'
THEME = Path(os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config') / 'obs-zmk-widget/theme.json'

KEY_NAMES = {ecodes.ecodes[name]: name for name in keymap.EVDEV_NAMES}
REL_NAMES = {
    ecodes.REL_X: 'REL_X', ecodes.REL_Y: 'REL_Y',
    ecodes.REL_WHEEL: 'REL_WHEEL', ecodes.REL_HWHEEL: 'REL_HWHEEL',
}


def log(message):
    print(message, flush=True)


# ── Pages ─────────────────────────────────────────────────────────────────────
def handle_request(connection, request):
    """Answers page requests; returns None to let a permitted WebSocket connection through."""
    port = connection.local_address[1]
    hosts = (f'127.0.0.1:{port}', f'localhost:{port}')
    # a foreign host name that resolves to 127.0.0.1 would make a web site look like our own page
    if request.headers.get('Host') not in hosts:
        return connection.respond(403, 'Wrong host\n')
    if request.headers.get('Upgrade', '').lower() == 'websocket':
        origin = request.headers.get('Origin')
        if origin in LOCAL_ORIGINS or origin in [f'http://{host}' for host in hosts]:
            return None
        return connection.respond(403, 'Wrong origin\n')
    page = PAGES.get(request.path.partition('?')[0])
    if not page:
        return connection.respond(404, 'Not found\n')
    path, kind = page
    response = connection.respond(200, path.read_text(encoding='utf-8'))
    del response.headers['Content-Type']
    response.headers['Content-Type'] = f'{kind}; charset=utf-8'
    response.headers['Cache-Control'] = 'no-cache'
    return response


def is_theme(value) -> bool:
    """The pages fill in whatever is missing, but cannot do without layer colors."""
    if not isinstance(value, dict):
        return False
    colors = value.get('layers')
    return isinstance(colors, list) and bool(colors) and all(isinstance(color, str) for color in colors)


def write_file(path: Path, text: str):
    """Replaces the file in one step, an interrupted write leaves the old one."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix('.tmp')
    temporary.write_text(text, encoding='utf-8')
    temporary.replace(path)


# ── Input devices ─────────────────────────────────────────────────────────────
def device_matches(device, wanted: str) -> bool:
    capabilities = device.capabilities()
    keys = capabilities.get(ecodes.EV_KEY, [])
    if not keys and ecodes.EV_REL not in capabilities:
        return False
    if wanted.startswith('/'):
        return os.path.realpath(wanted) == os.path.realpath(device.path)
    name = device.name.lower()
    is_zmk = (device.info.vendor, device.info.product) == ZMK_USB_ID or 'zmk' in name or 'corne' in name
    if wanted == 'auto':
        return is_zmk
    if wanted == 'any':
        return not is_zmk and all(k in keys for k in (ecodes.KEY_A, ecodes.KEY_Z, ecodes.KEY_SPACE))
    return wanted.lower() in name


# ── OS keyboard layout ────────────────────────────────────────────────────────
def os_layout_id(name: str) -> str:
    """Name of the active XKB layout → legend set of the widget."""
    name = name.lower()
    return next((layout for layout in ('russian', 'colemak') if layout in name), 'qwerty')


def find_niri_socket() -> str | None:
    path = os.environ.get('NIRI_SOCKET')
    if path and os.path.exists(path):
        return path
    # a user service may start before the compositor exports its environment
    return max(glob.glob(f'/run/user/{os.getuid()}/niri.*.sock'), key=os.path.getmtime, default=None)


def find_hyprland_instance() -> str | None:
    for path in glob.glob(f'/run/user/{os.getuid()}/hypr/*/.socket.sock'):
        return os.path.basename(os.path.dirname(path))
    return None


async def niri_layouts(path: str):
    """Yields the active layout name on every change (the stream `niri msg event-stream` prints)."""
    reader, writer = await asyncio.open_unix_connection(path, limit=16 * 1024 * 1024)
    try:
        writer.write(b'"EventStream"\n')
        await writer.drain()
        names = []
        async for line in reader:
            if b'"KeyboardLayout' not in line:
                continue
            event = json.loads(line)
            if changed := event.get('KeyboardLayoutsChanged'):
                names = changed['keyboard_layouts']['names']
                index = changed['keyboard_layouts']['current_idx']
            elif switched := event.get('KeyboardLayoutSwitched'):
                index = switched['idx']
            else:
                continue
            if index < len(names):
                yield names[index]
    finally:
        writer.close()


async def hyprland_layout(instance: str) -> str | None:
    """Hyprland tracks the layout per device and ZMK keyboards always report US, so ask the others."""
    process = await asyncio.create_subprocess_exec(
        'hyprctl', '-i', instance, 'devices', '-j',
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
    output, _ = await process.communicate()
    if process.returncode:
        return None
    keyboards = [k for k in json.loads(output)['keyboards'] if k.get('active_keymap')
                 and not any(word in k['name'].lower() for word in ('corne', 'zmk', 'vtwin'))]
    keyboards.sort(key=lambda k: 'at-translated' not in k['name'].lower())
    return keyboards[0]['active_keymap'] if keyboards else None


# ── Bridge ────────────────────────────────────────────────────────────────────
class Bridge:
    def __init__(self, config_path: Path, cache: Path = CACHE, theme_path: Path = THEME):
        self.config_path = config_path
        self.cache = cache
        self.theme_path = theme_path
        self.clients = set()
        self.tracker: KeyTracker | None = None
        self.device = 'auto'
        self.error = ''
        self.os_layout = 'qwerty'
        self.theme = self._load_theme()
        self._theme_timer: asyncio.TimerHandle | None = None
        self._watched: dict[Path, tuple | None] = {}
        self._configured_base = 0
        self._linger: asyncio.TimerHandle | None = None
        self._moving: dict[str, asyncio.TimerHandle] = {}

    # ── Layout files ──────────────────────────────────────────────────────────
    @staticmethod
    def _signature(path: Path):
        try:
            stat = path.stat()
        except OSError:
            return None
        return stat.st_mtime_ns, stat.st_size, stat.st_ino

    def load(self):
        """Reads the configuration and the layout. On an error the previous layout stays."""
        files, warnings = {self.config_path}, []
        previous = set(self._watched)
        try:
            config = keymap.load_config(self.config_path)
            layout = keymap.read_layout(config['keymap'], config['geometry'], config['labels'],
                                        config['emits'], files, warnings)
            if not 0 <= config['base_layer'] < len(layout['layers']):
                raise LayoutError(f'{self.config_path.name}: base_layer {config["base_layer"]} does not exist')
        except LayoutError as e:
            files |= previous
            self.error = str(e)
            log(f'[map] ERROR: {e} (configuration: {self.config_path})')
            if self.tracker:
                log('[map] the previous layout stays active')
            else:
                self._load_cached()
        else:
            for warning in dict.fromkeys(warnings):
                log(f'[map] {warning}')
            self.error = ''
            self.device = config['device']
            # a base layer picked in the widget survives a reload, a new one in the file wins
            base = config['base_layer']
            if self.tracker and base == self._configured_base:
                base = self.tracker.base
            self._configured_base = config['base_layer']
            self.tracker = KeyTracker(layout, base)
            self._save_cached(layout)
            log(f'[map] {config["keymap"].name}: {len(layout["layers"])} layers, {len(layout["keys"])} keys')
        self._watched = {path: self._signature(path) for path in files}
        self._cancel_timers()

    def _save_cached(self, layout):
        try:
            write_file(self.cache, json.dumps(layout, ensure_ascii=False))
        except OSError as e:
            log(f'[map] cannot save the last good layout: {e}')

    def _load_cached(self):
        try:
            self.tracker = KeyTracker(json.loads(self.cache.read_text(encoding='utf-8')))
            log('[map] using the last good layout')
        except (OSError, ValueError, KeyError):
            log('[map] there is no earlier layout to fall back to')

    # ── Theme ─────────────────────────────────────────────────────────────────
    def _load_theme(self) -> dict:
        try:
            theme = json.loads(self.theme_path.read_text(encoding='utf-8'))
        except FileNotFoundError:
            return {}
        except (OSError, ValueError) as e:
            log(f'[thm] cannot read {self.theme_path}: {e}')
            return {}
        return theme if is_theme(theme) else {}

    def set_theme(self, theme: dict):
        self.theme = theme
        if self._theme_timer:
            self._theme_timer.cancel()
        self._theme_timer = asyncio.get_running_loop().call_later(THEME_SAVE_S, self._save_theme)

    def _save_theme(self):
        self._theme_timer = None
        try:
            write_file(self.theme_path, json.dumps(self.theme, ensure_ascii=False, indent=2))
        except OSError as e:
            log(f'[thm] cannot save the theme: {e}')

    async def watch_files(self):
        while True:
            await asyncio.sleep(RELOAD_S)
            if any(self._signature(path) != old for path, old in self._watched.items()):
                self.load()
                self.send(*self.state())

    # ── WebSocket ─────────────────────────────────────────────────────────────
    def send(self, *messages: dict):
        for message in messages:
            broadcast(self.clients, json.dumps(message, ensure_ascii=False))

    def state(self) -> list[dict]:
        messages = [{'type': 'error', 'message': self.error}, {'type': 'layout', 'layout': self.os_layout}]
        if t := self.tracker:
            messages.insert(0, {
                'type': 'keymap', 'keys': t.layout['keys'], 'layers': t.layout['layers'],
                'combos': t.layout['combos'], 'stacks': t.stacks, 'holds': t.holds, 'base': t.base,
            })
        if self.theme:
            messages.append({'type': 'UPDATE_THEME', 'theme': self.theme})
        return messages

    async def handle_client(self, websocket):
        self.clients.add(websocket)
        log(f'[ws] client connected ({len(self.clients)} total)')
        try:
            for message in self.state():
                await websocket.send(json.dumps(message, ensure_ascii=False))
            async for raw in websocket:
                self._handle_message(raw, websocket)
        except ConnectionClosed:
            pass
        finally:
            self.clients.discard(websocket)
            log(f'[ws] client disconnected ({len(self.clients)} remaining)')

    def _handle_message(self, raw, sender):
        try:
            message = json.loads(raw)
        except ValueError:
            return
        if not isinstance(message, dict):
            return
        if message.get('type') == 'UPDATE_THEME' and is_theme(message.get('theme')):
            self.set_theme(message['theme'])
            broadcast(self.clients - {sender}, json.dumps(message, ensure_ascii=False))
        elif message.get('type') == 'set_base' and self.tracker:
            layer = message.get('layer')
            if type(layer) is int and 0 <= layer < len(self.tracker.layout['layers']):
                self._cancel_timers()
                self.tracker.set_base(layer)
                self.send(self.state()[0])

    # ── Key events ────────────────────────────────────────────────────────────
    def report(self, pressed: list[str], released: list[str]):
        if not self.tracker:
            return
        messages = self.tracker.report(pressed, released)
        if not messages:
            return
        self.send(*messages)
        if self._linger:
            self._linger.cancel()
            self._linger = None
        if self.tracker.settled:
            self._linger = asyncio.get_running_loop().call_later(LAYER_LINGER_S, self._settle)

    def _settle(self):
        self._linger = None
        self.tracker.reset()
        self.send({'type': 'reset'})

    def _move(self, name: str):
        """Pointer motion has no release event: every direction is a key held until a pause."""
        if timer := self._moving.get(name):
            timer.cancel()
        else:
            self.report([name], [])
        self._moving[name] = asyncio.get_running_loop().call_later(MOVE_HOLD_S, self._stop_moving, name)

    def _stop_moving(self, name):
        del self._moving[name]
        self.report([], [name])

    def _cancel_timers(self):
        for timer in (self._linger, *self._moving.values()):
            if timer:
                timer.cancel()
        self._linger = None
        self._moving.clear()

    def release_all(self):
        self._cancel_timers()
        if self.tracker:
            self.tracker.reset()
            self.send({'type': 'reset'})

    async def read_device(self, device):
        """Groups events into HID reports: the kernel ends each one with SYN_REPORT."""
        pressed, released = [], []
        try:
            async for event in device.async_read_loop():
                if event.type == ecodes.EV_KEY:
                    if name := KEY_NAMES.get(event.code):
                        if event.value == 1:
                            pressed.append(name)
                        elif event.value == 0:
                            released.append(name)
                elif event.type == ecodes.EV_REL:
                    if event.value and (name := REL_NAMES.get(event.code)):
                        self._move(name + ('+' if event.value > 0 else '-'))
                elif event.type == ecodes.EV_SYN:
                    if event.code == ecodes.SYN_DROPPED:
                        self.release_all()
                    elif pressed or released:
                        self.report(pressed, released)
                    pressed, released = [], []
        except OSError:
            pass
        finally:
            device.close()
            self.release_all()

    async def read_devices(self):
        """Reads every matching device at once and picks up reconnected ones."""
        readers: dict[tuple, asyncio.Task] = {}  # (path, inode) → reader
        ignored: set[tuple] = set()
        wanted, waiting = None, False
        while True:
            if wanted != self.device:
                for reader in readers.values():
                    reader.cancel()
                readers.clear()
                ignored.clear()
                wanted = self.device
            readers = {key: task for key, task in readers.items() if not task.done()}
            present = set()
            for path in evdev.list_devices():
                try:
                    key = (path, os.stat(path).st_ino)
                    present.add(key)
                    if key in readers or key in ignored:
                        continue
                    device = evdev.InputDevice(path)
                    if device_matches(device, wanted):
                        log(f'[dev] connected: {path}  ({device.name})')
                        readers[key] = asyncio.create_task(self.read_device(device))
                    else:
                        device.close()
                        ignored.add(key)
                except OSError:
                    continue  # unplugged while being examined
            ignored &= present
            if not readers and not waiting:
                log(f'[dev] no keyboard matches device = "{wanted}", waiting')
            waiting = not readers
            await asyncio.sleep(RESCAN_S)

    # ── OS layout ─────────────────────────────────────────────────────────────
    def set_os_layout(self, name: str):
        layout = os_layout_id(name)
        if layout != self.os_layout:
            self.os_layout = layout
            log(f'[lay] {layout}')
            self.send({'type': 'layout', 'layout': layout})

    async def follow_os_layout(self):
        while True:
            try:
                if path := find_niri_socket():
                    async for name in niri_layouts(path):
                        self.set_os_layout(name)
                elif (instance := find_hyprland_instance()) and (name := await hyprland_layout(instance)):
                    self.set_os_layout(name)
            except (OSError, ValueError, KeyError) as e:
                log(f'[lay] cannot read the OS layout: {e!r}')
                await asyncio.sleep(RESCAN_S)
            await asyncio.sleep(1)

    def serve(self, port: int = PORT):
        return serve(self.handle_client, HOST, port, process_request=handle_request)

    async def run(self):
        self.load()
        async with self.serve():
            log(f'[ws] widget: http://{HOST}:{PORT}/  theme editor: http://{HOST}:{PORT}/editor')
            await asyncio.gather(self.read_devices(), self.watch_files(), self.follow_os_layout())


def check(config_path: Path):
    """Reads the configuration and the layout once and prints the result."""
    warnings = []
    try:
        config = keymap.load_config(config_path)
        layout = keymap.read_layout(config['keymap'], config['geometry'], config['labels'],
                                    config['emits'], set(), warnings)
    except LayoutError as e:
        sys.exit(f'ERROR: {e}')
    for warning in dict.fromkeys(warnings):
        print(f'warning: {warning}')
    print(f'{len(layout["keys"])} keys, layers: {", ".join(layer["name"] for layer in layout["layers"])}')


def main():
    parser = argparse.ArgumentParser(description='Keyboard widget bridge')
    parser.add_argument('--config', type=Path, default=ROOT / 'config.toml', metavar='FILE')
    parser.add_argument('--check', action='store_true', help='check the configuration and the layout, then exit')
    args = parser.parse_args()
    if args.check:
        check(args.config.absolute())
        return
    # browsers open spare connections and drop them, the library reports each with a traceback
    logging.getLogger('websockets').setLevel(logging.CRITICAL)
    try:
        asyncio.run(Bridge(args.config.absolute()).run())
    except KeyboardInterrupt:
        pass
    except OSError as e:
        sys.exit(f'[ws] cannot listen on {HOST}:{PORT}: {e.strerror}')


if __name__ == '__main__':
    main()
