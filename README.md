# ZMK Keyboard Widget for OBS

Real-time key-press visualizer for OBS Studio. Draws your keyboard from its ZMK keymap, with live key highlights, layer indicators, mouse keys and a full theme editor — for ZMK keyboards over BLE or USB.

> Layers, legends and key positions are read from your `.keymap` and a ZMK physical layout. No code changes for another keyboard.

![widget preview](docs/preview.jpg)

---

## Features

- **Key highlights** — each key glows on press, fades on release with a configurable trail
- **Drawn from the keymap** — edit the `.keymap` and the picture changes, without a restart
- **Layer detection** — the active layer is worked out from the keys pressed ([limits](#what-is-detected-and-what-is-guessed))
- **Mouse keys** — movement, buttons and scrolling light up the keys bound to them
- **OS layout** — English / Russian / Colemak-DH legends follow niri or Hyprland
- **Theme editor** — full visual editor with 11 built-in themes, custom themes, live preview
- **Transparent background** — drops cleanly into any OBS scene

---

## How it works

```
ZMK keyboard (BLE / USB)
        │  evdev /dev/input/eventX          config.toml → .keymap + geometry
        ▼                                        │
  key-bridge.py  ◀───────────────────────────────┘
        │
        ├──────────── WebSocket ws://127.0.0.1:8765 ───▶  obs-widget.html
        │                                                   (OBS Browser Source)
        └─────────────────────────────────────────────────▶  theme-editor.html
                                                            (regular browser)
```

`key-bridge.py` reads HID events via **evdev**, finds the key and layer that produce them in the keymap, and sends key positions over a local WebSocket. The widget and the theme editor only draw what the bridge sends.

Key presses are never logged or stored. The bridge listens on 127.0.0.1 and refuses connections from web sites; only pages opened from disk and local programs can connect.

---

## Requirements

| Requirement | Notes |
|---|---|
| Linux | evdev — no Windows / macOS support |
| Python 3.11+ | |
| OBS Studio with Browser Source | `obs-studio-browser` on Arch; built-in on Ubuntu |
| ZMK keyboard | and its `.keymap` file |
| niri or Hyprland *(optional)* | Required for automatic OS layout switching |

---

## Quick start

```bash
git clone https://github.com/NoFilterA1/obs-zmk-widget
cd obs-zmk-widget
bash install.sh
```

`install.sh` will:
1. Create a Python venv and install dependencies
2. Create `config.toml` from `config.example.toml`
3. Install the `zmk-bridge.service` systemd user service (it is not enabled at login)
4. Add your user to the `input` group if needed

Then:
1. Set `keymap` and `geometry` in `config.toml` ([details](#keyboard-layout))
2. Start the bridge: `systemctl --user start zmk-bridge`
3. Open OBS → **Sources** → **+** → **Browser Source**
4. ✅ **Local file** → select `obs-widget.html`
5. Width **680**, Height **260** → **OK** (a smaller source scales the widget down)
6. Open `theme-editor.html` in a browser to customize

---

## Keyboard layout

Everything about the keyboard is set in `config.toml`:

```toml
keymap = "~/zmk-config/config/corne.keymap"
geometry = "layouts/corne-6col.dtsi"
```

- **`keymap`** — a ZMK `.keymap`. Use the file your firmware is built from, or drop another one anywhere and put its path here. Files it includes are looked up next to it, in `dts/` and in `include/`.
- **`geometry`** — a file with a `zmk,physical-layout` node. ZMK ships them in [`app/dts/layouts`](https://github.com/zmkfirmware/zmk/tree/main/app/dts/layouts).

The bridge picks up changes in these files within a second. If a file has an error, the message appears in the widget and in the journal, and the last valid layout stays on screen, even after a restart.

The widget shows what the *file* says. After editing the keymap, flash the keyboard too. Changes made in ZMK Studio are stored in the keyboard and are not visible here.

Hold-taps, mod-morphs and tap-dances show the second function in small print. Macros and unknown behaviors show their `display-name` or name. Transparent keys show the dimmed legend of the layer below. Combos are listed in the theme editor.

Two tables cover what a keymap cannot tell:

```toml
[labels]                      # replacement legends
default_layer = "QWERTY"      # layer, by node name
"&my_macro" = "MAIL"          # behavior
"&bt BT_SEL 0" = "PC"         # behavior with parameters

[emits]                       # key sent by a behavior written in C
"&my_shift" = "LSHIFT"
```

### What is detected and what is guessed

A keyboard sends key codes, never its layer. So:

| | |
|---|---|
| **Certain** | the key code; whether Shift was added by the firmware (`!` on a symbol layer) or pressed by hand |
| **Certain** | the key, if only one key in the keymap sends this code |
| **Guess** | the layer: the base layer if it has the code, otherwise the lowest layer that does |
| **Guess** | the key, if several keys send the same code |
| **Not visible** | holding a layer key alone; `&to`, `&tog` and combos that switch layers; keys that send nothing (`&bt`, `&rgb_ug`) |

A layer stays on screen for 0.8 s after its last key. If you switch the base layer on the keyboard (say, to Colemak), click its name in the widget (OBS: right-click → *Interact*) or in the theme editor, or set `base_layer` in `config.toml`. Keys typed by a macro light up as if pressed.

---

## Manual setup

### 1. Input group

```bash
sudo usermod -a -G input $USER
# log out and back in after this
```

### 2. Python dependencies

```bash
python3 -m venv venv
venv/bin/pip install -r requirements.txt
```

### 3. Systemd service

```bash
cp config.example.toml config.toml
sed "s|INSTALL_DIR|$PWD|g" systemd/zmk-bridge.service \
    > ~/.config/systemd/user/zmk-bridge.service
systemctl --user daemon-reload
systemctl --user start zmk-bridge.service
```

`launch-obs.sh` and `obs-script.py` start the service together with OBS. To run it from login instead: `systemctl --user enable zmk-bridge.service`.

Verify it's working:
```bash
journalctl --user -u zmk-bridge.service -f
```

Expected output:
```
[map] corne.keymap: 3 layers, 42 keys
[ws] listening on ws://127.0.0.1:8765
[dev] connected: /dev/input/eventX  (Corne Keyboard)
[dev] connected: /dev/input/eventY  (Corne Mouse)
```

### 4. OBS Browser Source

| Setting | Value |
|---|---|
| Local file | ✅ checked |
| File path | `/path/to/obs-zmk-widget/obs-widget.html` |
| Width | 680 |
| Height | 260 |
| Background colour | `#00000000` (transparent) |

---

## Theme editor

Open `theme-editor.html` in a Chromium-based browser. Firefox hides that the page is a local file, so the bridge refuses it.

**Sidebar** — 11 built-in themes grouped by *Color* and *Animated*. Your custom themes live in *My Themes*.

**Controls:**
- Key idle colors — background, border, label
- Per-layer accent colors — the glow when a key on that layer is pressed; layers without a color of their own repeat the first ones
- Animation effect — None / Glow Pulse / Rainbow / Breathe
- Trail duration — how long the fade lasts after key release

**Live preview** — changes apply to the OBS widget in real time (requires the bridge to be running).

**Workflow:**
1. Pick a built-in theme as a starting point (click it in the sidebar)
2. Adjust colors — the mini keyboard and OBS widget update instantly
3. **Save theme** → built-in: prompts for a name and saves as custom; custom: overwrites
4. Click **+** to create a new custom theme as a copy of the current one
5. Double-click a custom theme in the sidebar to rename it

---

## Choosing the keyboard

`device` in `config.toml`:

| Value | Devices |
|---|---|
| `"auto"` | every ZMK keyboard, USB and Bluetooth |
| `"any"` | every other keyboard |
| `"/dev/input/event5"` | one device |
| `"part of the name"` | devices whose name contains the text |

---

## Running manually (no systemd)

```bash
venv/bin/python key-bridge.py
venv/bin/python key-bridge.py --config other.toml
```

---

## OBS script (optional)

`obs-script.py` is an OBS Python script that starts and stops the bridge service together with OBS.

**Add it:** OBS → Tools → Scripts → **+** → select `obs-script.py`

---

## Troubleshooting

**Status dot stays red**
```bash
systemctl --user status zmk-bridge
journalctl --user -u zmk-bridge -n 40
```

**No key events at all**
```bash
groups $USER   # must include 'input'
```

**Keyboard not detected**
```bash
# List all evdev devices
python3 -c "import evdev; [print(p, evdev.InputDevice(p).name) for p in evdev.list_devices()]"
```
Then set the path or a part of the name as `device` in `config.toml`.

**A key shows a wrong or cryptic legend, or does not light up**

Add it to `[labels]` or `[emits]` in `config.toml`, see [Keyboard layout](#keyboard-layout).

**OS layout not switching automatically**

This needs **niri** or **Hyprland**. On other compositors, click the **QWR** / **РУС** / **CMK** button in the widget to cycle legends.

---

## Project structure

```
obs-zmk-widget/
├── config.example.toml   # Settings; your copy is config.toml
├── layouts/              # Sample ZMK keymap and geometry (Corne)
├── obs-widget.html       # OBS Browser Source — the keyboard overlay
├── theme-editor.html     # Theme editor — open in a regular browser
├── keyboard.js, .css     # Keyboard drawing shared by both pages
├── key-bridge.py         # Bridge: evdev → WebSocket
├── keymap.py             # Reads the .keymap and the geometry
├── tracker.py            # Finds the key and layer behind a key code
├── tests/                # python -m unittest discover tests
├── obs-script.py         # Optional OBS script to manage the service
├── launch-obs.sh         # Optional: launch OBS with NVIDIA offload + bridge start
├── requirements.txt      # Python deps (evdev, websockets, pcpp)
├── install.sh            # One-command installer
└── systemd/
    └── zmk-bridge.service
```

---

## License

[MIT](LICENSE). The files in `layouts/` come from [ZMK](https://github.com/zmkfirmware/zmk), MIT, Copyright (c) 2020 The ZMK Contributors.
