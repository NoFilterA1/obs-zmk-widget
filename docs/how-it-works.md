# How it works

```mermaid
flowchart LR
  kbd[ZMK keyboard] -- evdev --> bridge[bridge.py]
  files[config.toml, .keymap, geometry] --> bridge
  bridge -- WebSocket --> widget[web/obs-widget.html in OBS]
  bridge <-- WebSocket --> editor[theme editor in a browser]
```

| File | Role |
|---|---|
| `src/obs_zmk_widget/bridge.py` | reads input devices, serves the pages and the WebSocket, watches the files |
| `src/obs_zmk_widget/keymap.py` | parses the keymap and the geometry into what the widget draws |
| `src/obs_zmk_widget/tracker.py` | finds the key and the layer behind a key code |
| `web/keyboard.js`, `web/keyboard.css` | draw the keyboard, shared by both pages |
| `web/obs-widget.html`, `web/theme-editor.html` | the pages |

The pages know nothing about keys or layers, everything comes from the bridge.

## Finding the layer

ZMK sends a modifier it adds itself in the same HID report as the key, while a modifier pressed by hand arrives in an earlier one. This tells `!` on a symbol layer from Shift+1. The position and the layer are then looked up in an index of all codes the reachable layers can send, the base layer first.

## Messages

JSON over `ws://127.0.0.1:8765`. From the bridge:

| Type | Fields |
|---|---|
| `keymap` | `keys` (geometry), `layers`, `combos`, `stacks` (layers under each layer), `holds` (keys that activate it), `base` |
| `keydown` | `pos` (key numbers), `layer` |
| `keyup` | `pos` |
| `reset` | nothing is held, back to the base layer |
| `layout` | `layout`: `qwerty`, `russian` or `colemak` |
| `error` | `message`, empty when everything is fine |
| `UPDATE_THEME` | `theme` |

To the bridge: `UPDATE_THEME` with `theme`, and `set_base` with `layer`.

## Security

- Key presses go to connected widgets only. They are not logged or stored.
- The bridge listens on 127.0.0.1, it cannot be reached from the network.
- Any web site open in a browser can try to connect to a local port. The bridge refuses connections whose `Origin` is not its own page or a local file in OBS, and requests with a foreign `Host`.
- Programs running on the same computer can connect. The bridge does not protect from them.

## What the installer changes

| Where | What |
|---|---|
| project directory | `venv/` and `config.toml` |
| `~/.config/systemd/user/zmk-bridge.service` | the service, enabled at login |
| `/etc/udev/rules.d/70-zmk-widget.rules` | access to ZMK keyboards for the logged-in user; skipped if you are in the `input` group |

While running, the bridge writes the theme to `~/.config/obs-zmk-widget/theme.json` and the last valid layout to `~/.cache/obs-zmk-widget/`.

With the udev rule any program you run can read the ZMK keyboard, as with any device access on Linux. Other keyboards stay closed, unlike with the `input` group.
