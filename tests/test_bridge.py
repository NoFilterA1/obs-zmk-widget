import asyncio
import importlib.util
import json
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from evdev import ecodes as e
from websockets.asyncio.client import connect
from websockets.exceptions import InvalidStatus

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
spec = importlib.util.spec_from_file_location('key_bridge', ROOT / 'key-bridge.py')
key_bridge = importlib.util.module_from_spec(spec)
spec.loader.exec_module(key_bridge)


class FakeDevice:
    """Input device that delivers the given HID reports: [(type, code, value), ...]."""

    def __init__(self, *reports):
        self.reports = reports

    async def async_read_loop(self):
        for report in self.reports:
            for kind, code, value in [*report, (e.EV_SYN, e.SYN_REPORT, 0)]:
                yield SimpleNamespace(type=kind, code=code, value=value)

    def close(self):
        pass


def key(code, value):
    return e.EV_KEY, code, value


class BridgeTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.output = StringIO()
        redirect = redirect_stdout(self.output)
        redirect.__enter__()
        self.addCleanup(redirect.__exit__, None, None, None)

        self.directory = Path(directory.name)
        self.keymap = self.directory / 'my.keymap'
        shutil.copy(ROOT / 'layouts/corne.keymap', self.keymap)
        shutil.copy(ROOT / 'layouts/corne-6col.dtsi', self.directory / 'geometry.dtsi')
        self.config = self.directory / 'config.toml'
        self.config.write_text('keymap = "my.keymap"\ngeometry = "geometry.dtsi"\n')
        self.bridge = self.new_bridge()
        self.server = await self.bridge.serve(0)
        self.addAsyncCleanup(self.stop)
        self.host = f'127.0.0.1:{self.server.sockets[0].getsockname()[1]}'
        self.url = f'ws://{self.host}'

    def new_bridge(self):
        bridge = key_bridge.Bridge(self.config, self.directory / 'cache/last-good.json',
                                   self.directory / 'config/theme.json')
        bridge.load()
        return bridge

    async def stop(self):
        self.bridge.release_all()
        self.server.close()
        await self.server.wait_closed()

    async def receive(self, client, kind):
        async with asyncio.timeout(3):
            while (message := json.loads(await client.recv()))['type'] != kind:
                pass
        return message

    async def test_client_gets_layout_and_highlights(self):
        async with connect(self.url) as client:
            layout = await self.receive(client, 'keymap')
            self.assertEqual([layer['name'] for layer in layout['layers']], ['DEFAULT', 'LOWER', 'RAISE'])
            await self.receive(client, 'layout')
            await self.bridge.read_device(FakeDevice(
                [key(e.KEY_Q, 1)], [key(e.KEY_Q, 2)], [key(e.KEY_Q, 0)],
                [key(e.KEY_LEFTSHIFT, 1), key(e.KEY_1, 1)], [key(e.KEY_1, 0), key(e.KEY_LEFTSHIFT, 0)],
                [key(e.KEY_LEFT, 1)],
            ))
            messages = [json.loads(await client.recv()) for _ in range(6)]
        self.assertEqual(messages, [
            {'type': 'keydown', 'pos': [1], 'layer': 0}, {'type': 'keyup', 'pos': [1]},
            {'type': 'keydown', 'pos': [1], 'layer': 2}, {'type': 'keyup', 'pos': [1]},
            {'type': 'keydown', 'pos': [18], 'layer': 1}, {'type': 'reset'},
        ])
        self.assertNotIn('KEY_', self.output.getvalue())

    async def test_layer_returns_to_base(self):
        async with connect(self.url) as client:
            await self.receive(client, 'layout')
            self.bridge.report(['KEY_1'], [])
            self.bridge.report([], ['KEY_1'])
            self.assertEqual(self.bridge.tracker.layer, 1)
            await self.receive(client, 'reset')
        self.assertEqual(self.bridge.tracker.layer, 0)

    async def test_file_change_and_error(self):
        watcher = asyncio.create_task(self.bridge.watch_files())
        self.addCleanup(watcher.cancel)
        good = self.keymap.read_text()
        async with connect(self.url) as client:
            await self.receive(client, 'error')
            self.keymap.write_text(good.replace('&kp Q', '&kp F5', 1))
            layout = await self.receive(client, 'keymap')
            self.assertEqual(layout['layers'][0]['keys'][1]['t'], 'F5')

            self.keymap.write_text(good.replace('&kp Q', '', 1))
            layout = await self.receive(client, 'keymap')
            self.assertEqual(layout['layers'][0]['keys'][1]['t'], 'F5')
            self.assertIn('has 41 keys', (await self.receive(client, 'error'))['message'])

            # a restart with the broken file still has a layout to show
            self.assertEqual(self.new_bridge().state()[0]['layers'], layout['layers'])

            self.keymap.write_text(good)
            layout = await self.receive(client, 'keymap')
            self.assertEqual(layout['layers'][0]['keys'][1]['t'], 'Q')
            self.assertEqual((await self.receive(client, 'error'))['message'], '')

    async def test_web_sites_are_refused(self):
        with self.assertRaises(InvalidStatus):
            await connect(self.url, origin='https://example.com')
        with self.assertRaises(InvalidStatus):  # a web site whose name resolves to 127.0.0.1
            port = int(self.host.split(':')[1])
            await connect(f'ws://evil.example:{port}', origin=f'http://evil.example:{port}', host='127.0.0.1')
        for origin in ('file://', f'http://{self.host}'):
            async with connect(self.url, origin=origin) as client:
                await self.receive(client, 'keymap')

    async def test_pages(self):
        def get(path, **headers):
            try:
                with urlopen(Request(f'http://{self.host}{path}', headers=headers)) as response:
                    return response.status, response.headers.get_content_type()
            except HTTPError as e:
                with e:
                    return e.code, None

        for path, kind in {'/': 'text/html', '/?x=1': 'text/html', '/editor': 'text/html',
                           '/keyboard.js': 'text/javascript', '/keyboard.css': 'text/css'}.items():
            self.assertEqual(await asyncio.to_thread(get, path), (200, kind), path)
        for path in ('/config.toml', '/../config.toml', '//etc/passwd'):
            self.assertEqual((await asyncio.to_thread(get, path))[0], 404, path)
        self.assertEqual((await asyncio.to_thread(get, '/', Host='evil.example'))[0], 403)

    async def test_theme_reaches_widgets_and_survives_a_restart(self):
        theme = {'layers': ['#112233'], 'trailMs': 50}
        async with connect(self.url) as widget, connect(self.url) as editor:
            await self.receive(widget, 'layout')
            for broken in (None, {}, {'layers': []}, {'layers': [1]}):
                await editor.send(json.dumps({'type': 'UPDATE_THEME', 'theme': broken}))
            await editor.send(json.dumps({'type': 'UPDATE_THEME', 'theme': theme}))
            self.assertEqual((await self.receive(widget, 'UPDATE_THEME'))['theme'], theme)
        await asyncio.sleep(key_bridge.THEME_SAVE_S + 0.2)
        self.assertEqual(self.new_bridge().state()[-1], {'type': 'UPDATE_THEME', 'theme': theme})
        self.bridge.theme_path.write_text('{broken')
        self.assertEqual(self.new_bridge().theme, {})

    async def test_device_selection(self):
        def device(name, vendor=0, product=0):
            keys = {e.EV_KEY: [e.KEY_A, e.KEY_Z, e.KEY_SPACE]}
            return SimpleNamespace(name=name, path='/dev/input/event99', capabilities=lambda: keys,
                                   info=SimpleNamespace(vendor=vendor, product=product))

        renamed, other = device('VTwin Keyboard', *key_bridge.ZMK_USB_ID), device('AT Keyboard')
        for wanted, expected in (('auto', (True, False)), ('any', (False, True)), ('vtwin', (True, False))):
            matches = tuple(key_bridge.device_matches(d, wanted) for d in (renamed, other))
            self.assertEqual(matches, expected, wanted)


if __name__ == '__main__':
    unittest.main()
