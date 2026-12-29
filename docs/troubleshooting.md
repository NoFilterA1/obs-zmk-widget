# Troubleshooting

Start with the log of the bridge:

```bash
journalctl --user -u zmk-bridge -n 40
```

A working bridge prints something like this:

```
[map] corne.keymap: 3 layers, 42 keys
[ws] widget: http://127.0.0.1:8765/  theme editor: http://127.0.0.1:8765/editor
[dev] connected: /dev/input/event5  (Corne Keyboard)
```

## The widget is empty in OBS, but works in a browser

Open <http://127.0.0.1:8765/> in a browser. If the keyboard is there and the source in OBS shows nothing at all, not even the dot, OBS fails to draw browser sources with hardware acceleration. This happens on some Linux systems, and when OBS is started with `--disable-gpu`. Entering the address instead of the local file does not help.

Turn off **Settings → Advanced → Enable Browser Source Hardware Acceleration** and restart OBS.

If the source has no frame in the preview either, check that it and its group are not hidden in the list of sources.

## The dot in the widget is red

If you opened `obs-widget.html` in a browser, open <http://127.0.0.1:8765/> instead: the file works only in OBS. Otherwise the bridge is not running.

```bash
systemctl --user status zmk-bridge
systemctl --user restart zmk-bridge
```

`cannot listen on 127.0.0.1:8765` means that another copy is running, for example one started by hand.

If you moved the project directory, run `./install.sh` again.

## The keyboard is not found

The log says `no keyboard matches device = "auto"`. Either the keyboard has an ID or a name the bridge does not know, or you have no access to it. List all keyboards, no access is needed for this:

```bash
grep -E '^(I|N)' /proc/bus/input/devices
```

- **`Vendor=1d50 Product=615e`**: this is the default ZMK ID, so access is missing. Check that `/etc/udev/rules.d/70-zmk-widget.rules` exists, otherwise run `./install.sh` again, then reconnect the keyboard.
- **Another ID**: set `device` in `config.toml` to a part of the name. For access, copy the last line of the rule file with the ID of your keyboard, then run:

  ```bash
  sudo udevadm control --reload
  sudo udevadm trigger --subsystem-match=input --action=change
  ```

The rule needs systemd-logind or elogind. Without them, join the `input` group and log in again. Every program you run can then read every keyboard:

```bash
sudo usermod -aG input "$USER"
```

## Keys do not light up, but the keyboard is connected

The key code is not in the keymap the widget reads. Check that `keymap` in `config.toml` is the file your firmware was built from. A key with a behavior written in C needs an entry in [`[emits]`](configuration.md#legends).

## The widget shows an error about the geometry

See [Geometry](configuration.md#geometry).

## A wrong layer is highlighted

The keyboard does not report its layer, the widget [guesses it](../README.md#what-is-detected-and-what-is-guessed). If the base layer is wrong, click the right one in the widget.

## The theme editor does not connect

Open it at <http://127.0.0.1:8765/editor>. Opened as a file it cannot connect.

## evdev fails to install

It is compiled during installation. Install the packages listed under [Requirements](../README.md#requirements) and run `./install.sh` again.
