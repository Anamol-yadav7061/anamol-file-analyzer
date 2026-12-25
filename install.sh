#!/usr/bin/env bash
# =============================================================================
# ANAMOL FILE ANALYZER — Universal POSIX Installer
# Termux (Android) | Kali / Ubuntu / Debian / Fedora / Arch / Alpine | macOS | WSL
#
#   curl -fsSL <raw-url>/install.sh | bash
#   bash install.sh
#
# Safe: no rm -rf, no hardcoded /sdcard or $PREFIX, no blind package installs.
# =============================================================================
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-.}")" && pwd)"

# For `curl ... | bash`, fetch package files into a temp dir first
if [ ! -f "$DIR/bootstrap.py" ]; then
    BASE="${ANAMOL_BASE_URL:-https://raw.githubusercontent.com/Anamol-yadav7061/anamol-file-analyzer/main}"
    DIR="$(mktemp -d)"
    for f in bootstrap.py pyproject.toml README.md LICENSE \
             anamol_analyzer/__init__.py anamol_analyzer/__main__.py \
             anamol_analyzer/cli.py anamol_analyzer/core.py \
             anamol_analyzer/media.py anamol_analyzer/archive.py \
             anamol_analyzer/platform_utils.py anamol_analyzer/theme.py; do
        mkdir -p "$DIR/$(dirname "$f")"
        if command -v curl >/dev/null 2>&1; then
            curl -fsSL "$BASE/$f" -o "$DIR/$f"
        elif command -v wget >/dev/null 2>&1; then
            wget -qO "$DIR/$f" "$BASE/$f"
        else
            echo "❌ curl or wget required (or clone the repo and run bash install.sh)."
            exit 1
        fi
    done
fi

echo "💎 ANAMOL FILE ANALYZER — Cross-Platform Installer"
echo "🖥️  OS: $(uname -s) $(uname -m)"

SUDO=""
if [ "$(id -u)" -ne 0 ] && command -v sudo >/dev/null 2>&1; then
    SUDO="sudo"
fi

# Optional deep-metadata tools (the tool works without them via pure Python)
install_optional() {
    if [ -n "${PREFIX:-}" ] && [[ "$PREFIX" == *com.termux* ]]; then
        echo "📱 Termux detected — installing optional exiftool & ffmpeg/ffprobe..."
        pkg install -y exiftool ffmpeg || true
        [ -d "$HOME/storage/shared" ] || termux-setup-storage || true
    elif command -v brew >/dev/null 2>&1; then
        echo "🍎 macOS / Homebrew detected — optional exiftool & ffmpeg..."
        brew install exiftool ffmpeg || true
    elif command -v apt-get >/dev/null 2>&1; then
        echo "🐧 Debian/Ubuntu/Kali — optional exiftool & ffmpeg..."
        $SUDO apt-get install -y libimage-exiftool-perl ffmpeg || true
    elif command -v dnf >/dev/null 2>&1; then
        $SUDO dnf install -y perl-Image-ExifTool ffmpeg || true
    elif command -v pacman >/dev/null 2>&1; then
        $SUDO pacman -Sy --noconfirm perl-image-exiftool ffmpeg || true
    elif command -v apk >/dev/null 2>&1; then
        $SUDO apk add --no-cache exiftool ffmpeg || true
    elif command -v zypper >/dev/null 2>&1; then
        $SUDO zypper install -y perl-Image-ExifTool ffmpeg || true
    else
        echo "ℹ️  No known package manager — pure-Python mode will still work."
    fi
}

# Skip optional installs with --minimal
if [[ " $* " != *" --minimal "* ]]; then
    install_optional
else
    echo "ℹ️  --minimal: pure-Python mode, skipping optional system tools."
fi

PYTHON="${PYTHON:-$(command -v python3 || command -v python || true)}"
if [ -z "$PYTHON" ]; then
    echo "❌ Python 3.9+ not found. Install Python and re-run."
    exit 1
fi

echo "🐍 Python: $($PYTHON --version)"
args=()
for arg in "$@"; do
    [ "$arg" = "--minimal" ] || args+=("$arg")
done
exec "$PYTHON" "$DIR/bootstrap.py" ${args[@]+"${args[@]}"}
