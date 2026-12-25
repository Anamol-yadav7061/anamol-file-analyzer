# Changelog

## [1.0.0] - 2026-12-25

### Added
- Full cross-platform support: Termux (Android), Windows, Linux (Kali/Ubuntu/Fedora/Arch/Alpine), macOS, WSL.
- Universal `bootstrap.py`, `install.sh`, `install.bat`, `install.ps1` installers.
- Python package with `analyze`, `photo`, `fileinfo`, `anamol-analyze` console commands and `python -m anamol_analyzer`.
- Analysis for **any file** (not only photos/videos): magic-byte type detection, MIME, hashes (SHA-256/MD5),
  timestamps, permissions, embedded URLs/emails, printable strings, text preview.
- Deep inspection for ZIP/JAR/APK/Office, TAR, PDF, JSON, XML/HTML/SVG, CSV and text/scripts.
- Optional `exiftool` and `ffprobe` integration with pure-Python fallbacks (PNG/JPEG/WebP/GIF/WAV/MP4/TIFF/EXIF GPS).
- Safety flags: extension/magic mismatch, double extensions, executables, piped download-execute patterns,
  world-writable permissions, Zip Slip / path traversal, GPS & identifying metadata exposure.
- `--json`, `--report`, `--all`, `--recent`, `--media-only`, `--online`, `--no-color`, `--about`, `--version`.
- `ANALYZE_DIR`, `NO_COLOR`, `NO_BANNER`, `FORCE_COLOR` environment variables.
- Complete English README, CONTRIBUTING, LICENSE.

### Removed / Security fixes (from original `analysis photo.sh`)
- Removed dangerous `rm -rf "$PREFIX/opt/photoinfo" "$PREFIX/bin/photo"` (unsafe when `$PREFIX` is empty).
- Removed unconditional `pkg update -y` / `pkg install -y` and `sleep 10`.
- Removed hardcoded Termux-only paths (`/sdcard/*`, `$PREFIX`, Termux shebang).
- Reverse-geocoding is now **off by default** (`--online` opt-in with privacy warning) instead of silently
  sending GPS coordinates to OpenStreetMap.
- No crash when `exiftool` is absent.
