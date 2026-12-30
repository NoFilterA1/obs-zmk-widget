# Configuration

Everything is set in `config.toml`. The bridge picks up changes in it, in the keymap and in the files the keymap includes within a second. If a file has an error, the message appears in the widget and the last valid layout stays on screen, even after a restart.

To check the files without the widget:

```bash
PYTHONPATH=src venv/bin/python -m obs_zmk_widget.bridge --check
```

## Keymap

```toml
keymap = "~/zmk-config/config/corne.keymap"
```

Use the file your firmware is built from. Files it includes are looked up next to it, in `dts/` and in `include/`. Headers of ZMK itself are not needed. If the keymap uses macros from a third-party header, such as `zmk-helpers/helper.h`, put a copy of it into `include/` next to the keymap and include it with the same path.

How bindings are shown:

| Binding | Legend |
|---|---|
| hold-tap, mod-morph, tap-dance | the second function in small print |
| macro, unknown behavior | its `display-name`, or its name |
| `&trans` | the dimmed legend of the layer below |
| combo | listed in the theme editor |

Keys typed by a macro light up as if they were pressed.

## Geometry

Key positions are found by the file name of the keymap: `corne.keymap` gets the Corne. If the name is not known, or the board has several variants with the same number of keys, set one yourself:

```toml
geometry = "foostan/corne/6column"                # a bundled one
geometry = "~/zmk-config/my_board-layouts.dtsi"   # a file with a "zmk,physical-layout" node
```

A keymap that contains a `zmk,physical-layout` node itself needs no setting. The bundled names and the file format are in [layouts/README.md](../layouts/README.md).

## Legends

```toml
[labels]                      # replacement legends
default_layer = "QWERTY"      # layer, by node name
"&my_macro" = "MAIL"          # behavior
"&bt BT_SEL 0" = "PC"         # behavior with parameters

[emits]                       # key sent by a behavior written in C
"&my_shift" = "LSHIFT"
```

`[emits]` is needed when a key does not light up because its behavior is not described in the keymap.

## Keyboard

`device` selects the input devices to read:

| Value | Devices |
|---|---|
| `"auto"` | every ZMK keyboard, USB and Bluetooth |
| `"any"` | every other keyboard |
| `"/dev/input/event5"` | one device |
| `"part of the name"` | devices whose name contains the text |

`"auto"` recognizes the default ID of ZMK, `1d50:615e`, and names with "zmk" or "corne". For a board with its own ID, such as the Glove80, use a part of its name. Everything except `"auto"` also needs [access to the device](troubleshooting.md#the-keyboard-is-not-found).

## Base layer

```toml
base_layer = 0
```

The layer the keyboard rests on. Clicking a layer in the widget or in the theme editor changes it until the bridge restarts.

## OS layout

Legends switch between English, Russian and Colemak together with the layout of **niri** or **Hyprland**. On other desktops click the **QWR** / **РУС** / **CMK** button in the widget.

## Starting together with OBS

The installer starts the bridge at login. To run it only while OBS is open:

```bash
systemctl --user disable --now zmk-bridge
```

Then add `integrations/obs-script.py` in OBS under **Tools → Scripts → +**. It starts the service with OBS and stops it on exit. This does not work in the Flatpak version of OBS, which cannot control services.

## Without systemd

```bash
PYTHONPATH=src venv/bin/python -m obs_zmk_widget.bridge
PYTHONPATH=src venv/bin/python -m obs_zmk_widget.bridge --config other.toml
```
