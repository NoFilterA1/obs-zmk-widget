# ZMK Keyboard Widget for OBS

<div align="center">
  <a href="README.md"><img src="assets/flags/gb.svg" width="18" height="12" alt=""> English</a>&nbsp;&nbsp;&nbsp;
  <a href="README.ru.md"><img src="assets/flags/ru.svg" width="18" height="12" alt=""> Русский</a>
</div>

![Text is typed on a Corne, the legends change with the active layer](assets/banner.svg)

Shows your [ZMK](https://zmk.dev) keyboard on stream: keys light up as you press them, and the legends follow the active layer. The picture is drawn from your own `.keymap`, so there is nothing to redraw by hand.

- **Your keymap** — layers, legends, hold-taps, combos and mouse keys come from the `.keymap` file; edits show up within a second
- **Your keyboard** — key positions of [72 layouts](layouts/README.md) are included, any other ZMK physical layout can be added
- **Themes** — 11 built-in ones and an editor with a live preview
- **OS layout** — English, Russian and Colemak legends follow niri or Hyprland
- **Private** — key presses are never logged or stored, and web sites cannot connect to the widget

## Requirements

- Linux with Python 3.11 or newer. Windows and macOS are not supported.
- OBS Studio with the Browser source
- A ZMK keyboard, over USB or Bluetooth, and its `.keymap` file

The bridge is distribution-independent at the application level. The installer works automatically on
Arch, Debian/Ubuntu, Fedora and openSUSE, and falls back to a manual dependency hint on other Linux
distributions. It uses standard Linux interfaces only: `udev`, `systemd --user` when available, and
`/dev/input`. Without a user systemd session, run the bridge manually.
## Documentation
- [Contributing](CONTRIBUTING.md) · [Changelog](CHANGELOG.md)
Русская версия этого README: [README.ru.md](README.ru.md).

The installer compiles one Python package, so it needs a compiler and headers:

| System | Command |
|---|---|
| Arch | `sudo pacman -S --needed python gcc linux-api-headers` |
| Debian, Ubuntu 24.04+ | `sudo apt install python3-venv python3-dev gcc linux-libc-dev` |
| Fedora | `sudo dnf install python3-devel gcc kernel-headers` |

## Installation

**1.** Download and install, giving the path to your keymap:

```bash
git clone https://github.com/NoFilterA1/obs-zmk-widget
cd obs-zmk-widget
./install.sh ~/zmk-config/config/corne.keymap
```

The script creates a Python environment in this directory, starts a user service and asks for `sudo` once, to let you read ZMK keyboards ([what exactly it changes](docs/how-it-works.md#what-the-installer-changes)).

**2.** In OBS add **Sources → + → Browser**, tick **Local file**, select `web/obs-widget.html` from this directory, and set the width to **680** and the height to **260**. The background is transparent:

![The widget with the Raise layer active](assets/widget.png)

**3.** Press a key. If nothing lights up, see [Troubleshooting](docs/troubleshooting.md).

If the widget says that no geometry is known for your keymap, set `geometry` in `config.toml` to one of the names it lists, or [add your own](layouts/README.md). The change is picked up without a restart.

## Themes

Open <http://127.0.0.1:8765/editor> in a browser. The widget changes while you edit, and keeps the last theme.

![Theme editor](assets/theme-editor.png)

## What is detected and what is guessed

A keyboard sends key codes, never its layer. The widget works the layer out from the codes:

| | |
|---|---|
| **Certain** | the key code, and whether Shift was added by the firmware (`!` on a symbol layer) or pressed by hand |
| **Certain** | the key, if only one key in the keymap sends this code |
| **Guess** | the layer: the base layer if it has the code, otherwise the lowest layer that does |
| **Guess** | the key, if several keys send the same code |
| **Not visible** | holding a layer key alone; `&to`, `&tog` and combos that switch layers; keys that send nothing (`&bt`, `&rgb_ug`) |

If you switch the base layer on the keyboard, for example to Colemak, click its name in the widget (in OBS: right-click → *Interact*) or in the theme editor.

The widget shows what the *file* says. Changes made in ZMK Studio are stored in the keyboard and are not visible here.

## Documentation

- [Configuration](docs/configuration.md): keymap, geometry, legends, choosing the keyboard, starting together with OBS
- [Troubleshooting](docs/troubleshooting.md)
- [How it works](docs/how-it-works.md): components, protocol, security
- [Contributing](CONTRIBUTING.md) · [Changelog](CHANGELOG.md)

## Update and removal

```bash
git pull && ./install.sh    # keeps config.toml and the theme
./uninstall.sh              # then delete the directory
```

## License

[MIT](LICENSE). The files in `layouts/` come from [ZMK](https://github.com/zmkfirmware/zmk), MIT, Copyright (c) 2020 The ZMK Contributors.
