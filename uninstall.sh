#!/usr/bin/env bash
# Removes what install.sh put outside this directory. Settings and the theme stay.
set -euo pipefail

UNIT="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user/zmk-bridge.service"
RULE=/etc/udev/rules.d/70-zmk-widget.rules

if [ -e "$UNIT" ]; then
  systemctl --user disable --now zmk-bridge.service || true
  rm -f "$UNIT"
  systemctl --user daemon-reload || true
  echo "Removed $UNIT"
fi

if [ -e "$RULE" ]; then
  sudo rm -f "$RULE"
  sudo udevadm control --reload
  sudo udevadm trigger --subsystem-match=input --action=change
  echo "Removed $RULE"
fi

rm -rf "${XDG_CACHE_HOME:-$HOME/.cache}/obs-zmk-widget"
echo "The theme is in ${XDG_CONFIG_HOME:-$HOME/.config}/obs-zmk-widget, delete it if you do not need it."
echo "Now delete the directory $(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
