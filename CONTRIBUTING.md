# Contributing

Bug reports and pull requests are welcome. For a keyboard that is drawn wrong, please attach the `.keymap` and the output of `PYTHONPATH=src venv/bin/python -m obs_zmk_widget.bridge --check`.

## Setup

```bash
python3 -m venv venv
venv/bin/pip install -r requirements.txt ruff
```

## Checks

CI runs the same commands:

```bash
venv/bin/python -m unittest discover tests
venv/bin/ruff check .
shellcheck install.sh uninstall.sh
```

The tests need no keyboard: they feed HID reports to the bridge directly.

## Conventions

- Plain Python and JavaScript, no build step. A new dependency needs a good reason.
- The pages do not know any keys or layers, that knowledge belongs to `src/obs_zmk_widget/keymap.py`.
- Errors in user files are raised as `LayoutError` with the file and the line, the message is shown in the widget.
- Key presses are never logged.
- [How it works](docs/how-it-works.md) describes the components and the messages.
