#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "=== Streamer Calyx - Fedora Linux Setup ==="

if command -v dnf >/dev/null 2>&1; then
  echo "[1/4] Installing Fedora system dependencies via dnf..."
  sudo dnf install -y \
    python3 python3-pip python3-devel gcc \
    ffmpeg-free-devel pkgconf-pkg-config openssl-devel libffi-devel \
    qt6-qtmultimedia pipewire-alsa pulseaudio-libs \
    libxcb xcb-util-cursor libxkbcommon-x11 libX11 \
    xdg-utils xdotool
else
  echo "[WARN] dnf not found; skipping system package install."
fi

echo "[2/4] Creating Python virtual environment (.venv)..."
python3 -m venv .venv
source .venv/bin/activate

echo "[3/4] Installing Python dependencies..."
pip install --upgrade pip
pip install -r requirements.txt

echo "[4/4] Installing desktop launcher & icon..."
APP_DIR="$HOME/.local/share/applications"
ICON_DIR="$HOME/.local/share/icons/hicolor/256x256/apps"
mkdir -p "$APP_DIR" "$ICON_DIR"
cp "$SCRIPT_DIR/icon.png" "$ICON_DIR/streamercalyx.png"

sed "s|^Exec=.*|Exec=\"$SCRIPT_DIR/start_calyx.sh\"|; s|^Icon=.*|Icon=$ICON_DIR/streamercalyx.png|" \
  "$SCRIPT_DIR/packaging/linux/streamercalyx.desktop" > "$APP_DIR/streamercalyx.desktop"

chmod +x "$SCRIPT_DIR/start_calyx.sh"
update-desktop-database "$APP_DIR" >/dev/null 2>&1 || true

echo "=== Setup Complete! Launch via ./start_calyx.sh or your Fedora application menu. ==="
