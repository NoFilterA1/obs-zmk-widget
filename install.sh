#!/usr/bin/env bash
# Installs the keyboard widget for the current user. Safe to run again, for example after an update.
#
# Usage: ./install.sh [PATH_TO_YOUR.keymap]
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
UNIT_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
UNIT="$UNIT_DIR/zmk-bridge.service"
RULE=/etc/udev/rules.d/70-zmk-widget.rules
PYTHON="${PYTHON:-python3}"
VENV_PYTHON="$REPO/venv/bin/python"

step() { printf '\n==> %s\n' "$*"; }
note() { printf '    %s\n' "$*"; }
die()  { printf '\nERROR: %s\n' "$*" >&2; exit 1; }

[ "$(uname -s)" = Linux ] || die "the bridge reads Linux input devices, other systems are not supported"
[ "$(id -u)" -ne 0 ] || die "run this as your own user; sudo is asked for when it is needed"

# ── Python packages ───────────────────────────────────────────────────────────
packages_hint() {
  if command -v pacman >/dev/null; then echo "sudo pacman -S --needed python gcc linux-api-headers"
  elif command -v apt-get >/dev/null; then echo "sudo apt install python3-venv python3-dev gcc linux-libc-dev"
  elif command -v dnf >/dev/null; then echo "sudo dnf install python3-devel gcc kernel-headers"
  elif command -v zypper >/dev/null; then echo "sudo zypper install python3-devel gcc linux-glibc-devel"
  else echo "install Python 3.11+ with its headers, gcc and the Linux kernel headers"
  fi
}

step "Installing Python packages into $REPO/venv"
command -v "$PYTHON" >/dev/null || die "Python is not installed. Run: $(packages_hint)"
"$PYTHON" -c 'import sys; sys.exit(sys.version_info < (3, 11))' \
  || die "Python 3.11 or newer is needed, this is $("$PYTHON" -V). For another one: PYTHON=python3.12 ./install.sh"

# a venv stops working after a system upgrade of Python
if ! "$VENV_PYTHON" -c '' 2>/dev/null; then
  "$PYTHON" -m venv --clear "$REPO/venv" || die "cannot create a venv. Run: $(packages_hint)"
fi
"$VENV_PYTHON" -m pip install -q --disable-pip-version-check -r "$REPO/requirements.txt" \
  || die "evdev is compiled during installation and needs a compiler and headers. Run: $(packages_hint)"

# ── Settings ──────────────────────────────────────────────────────────────────
step "Settings: $REPO/config.toml"
if [ -e "$REPO/config.toml" ]; then
  note "kept as it is"
  [ $# -eq 0 ] || note "$1 is ignored, set it as \"keymap\" in config.toml"
else
  keymap="${1:-}"
  if [ -z "$keymap" ] && [ -t 0 ]; then
    read -r -e -p "    Path to your ZMK .keymap file (Enter for the sample Corne): " keymap
  fi
  if [ -n "$keymap" ]; then
    keymap="${keymap/#\~/$HOME}"
    [ -f "$keymap" ] || die "there is no file $keymap"
    keymap="$(realpath -- "$keymap")"
  fi
  "$VENV_PYTHON" - "$REPO" "$keymap" <<'PY'
import json
import sys
from pathlib import Path

repo, keymap = Path(sys.argv[1]), sys.argv[2]
text = (repo / 'config.example.toml').read_text(encoding='utf-8')
if keymap:
    text = text.replace('keymap = "layouts/corne.keymap"', f'keymap = {json.dumps(keymap, ensure_ascii=False)}', 1)
(repo / 'config.toml').write_text(text, encoding='utf-8')
PY
fi
if ! PYTHONPATH="$REPO/src" "$VENV_PYTHON" -m obs_zmk_widget.bridge --check 2>&1 | sed 's/^/    /'; then
  note "Correct config.toml, the bridge picks up the change by itself."
fi

# ── Access to the keyboard ────────────────────────────────────────────────────
step "Access to the keyboard"
if [[ " $(id -nG) " == *" input "* ]]; then
  note "you are in the 'input' group already"
elif [ -r "$RULE" ] && [ "$(<"$REPO/packaging/udev/70-zmk-widget.rules")" = "$(<"$RULE")" ]; then
  note "$RULE is installed already"
else
  note "A udev rule lets the logged-in user read ZMK keyboards, and no other input devices."
  if sudo install -Dm644 "$REPO/packaging/udev/70-zmk-widget.rules" "$RULE" \
      && sudo udevadm control --reload && sudo udevadm trigger --subsystem-match=input --action=change; then
    note "installed $RULE"
  else
    note "NOT installed. Without it the bridge cannot see the keyboard, see docs/troubleshooting.md"
  fi
fi

# ── Service ───────────────────────────────────────────────────────────────────
step "Service"
if systemctl --user show-environment >/dev/null 2>&1; then
  # versions before 1.0 had a second service
  if [ -e "$UNIT_DIR/zmk-bridge-any.service" ]; then
    systemctl --user disable --now zmk-bridge-any.service
    rm "$UNIT_DIR/zmk-bridge-any.service"
  fi
  [ -e "$UNIT" ] && installed=1 || installed=0
  mkdir -p "$UNIT_DIR"
  path="${REPO//%/%%}"  # "%" has a meaning in unit files
  unit="$(<"$REPO/packaging/systemd/zmk-bridge.service")"
  printf '%s\n' "${unit//INSTALL_DIR/"$path"}" > "$UNIT"
  systemctl --user daemon-reload
  if [ "$installed" = 1 ]; then
    systemctl --user try-restart zmk-bridge.service
    note "updated; start: systemctl --user start zmk-bridge"
  else
    systemctl --user enable --now zmk-bridge.service
    note "running, and starts at login"
    note "to run it only together with OBS: systemctl --user disable zmk-bridge, then add integrations/obs-script.py to OBS"
  fi
else
  note "there is no systemd user session, start the bridge yourself:"
  note "PYTHONPATH=\"$REPO/src\" \"$VENV_PYTHON\" -m obs_zmk_widget.bridge"
fi

step "Done"
note "OBS: Sources → + → Browser → Local file → $REPO/web/obs-widget.html"
note "     Width 680, Height 260"
note "Theme editor: http://127.0.0.1:8765/editor"
