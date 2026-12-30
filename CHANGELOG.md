# Changelog

## Unreleased

### Added

- Layers, legends and combos are read from your `.keymap`, and key positions from a ZMK physical layout. Edits show up without a restart.
- 72 key geometries from ZMK, chosen by the name of the keymap.
- All key codes of ZMK that Linux passes on, and the `ZMK_MACRO` helpers.
- The bridge serves the theme editor at <http://127.0.0.1:8765/editor>, so it works in Firefox too.
- `-m obs_zmk_widget.bridge --check` checks the configuration.
- `uninstall.sh`.
- OS layout detection for niri.

### Changed

- `install.sh` takes the path to the keymap, names missing packages and starts the service at login.
- Access to the keyboard is given by a udev rule for ZMK keyboards. Joining the `input` group is no longer needed.
- The keyboard is chosen by `device` in `config.toml`, there is only one service.
- Python 3.11 is required.

### Fixed

- The theme is kept after the bridge or OBS restarts.
- The theme editor no longer drops unsaved changes when a theme is copied or another one is selected.
- The service starts from a directory with spaces in its path.
- Web sites can no longer connect to the bridge and read key presses.

### Removed

- `launch-obs.sh`. `integrations/obs-script.py` starts the bridge together with OBS.
- `zmk-bridge-any.service`. Set `device = "any"` instead.
