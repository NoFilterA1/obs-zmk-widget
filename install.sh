#!/usr/bin/env bash
set -e

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  ZMK Widget — installer"
echo "  Install path: $REPO"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

# ── 1. Python venv ────────────────────────────────────────
if [ ! -d "$REPO/venv" ]; then
  echo "[1/4] Creating Python venv..."
  python3 -m venv "$REPO/venv"
else
  echo "[1/4] venv already exists — skipping"
fi

echo "[2/4] Installing Python dependencies..."
"$REPO/venv/bin/pip" install -q -r "$REPO/requirements.txt"

[ -e "$REPO/config.toml" ] || cp "$REPO/config.example.toml" "$REPO/config.toml"

# ── 2. systemd user service ──────────────────────────────
echo "[3/4] Installing the systemd user service..."
SYSTEMD_DIR="$HOME/.config/systemd/user"
mkdir -p "$SYSTEMD_DIR"
sed "s|INSTALL_DIR|$REPO|g" "$REPO/systemd/zmk-bridge.service" > "$SYSTEMD_DIR/zmk-bridge.service"

# Earlier versions had a second service; config.toml selects the keyboard now
if [ -e "$SYSTEMD_DIR/zmk-bridge-any.service" ]; then
  systemctl --user disable --now zmk-bridge-any.service
  rm "$SYSTEMD_DIR/zmk-bridge-any.service"
fi

systemctl --user daemon-reload

# ── 3. input group ────────────────────────────────────────
echo "[4/4] Checking input group..."
if groups "$USER" | grep -qw input; then
  echo "      ✓ Already in 'input' group"
else
  echo "      Adding $USER to 'input' group..."
  sudo usermod -a -G input "$USER"
  echo "      ⚠  Log out and back in for this to take effect."
fi

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  Done! Set your keymap in config.toml, then start the bridge:"
echo "    systemctl --user start zmk-bridge.service"
echo "  launch-obs.sh and obs-script.py start it together with OBS."
echo ""
echo "  Then add obs-widget.html as a Browser Source in OBS."
echo "  Open theme-editor.html in a browser to customize."
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
