# 💎 ANAMOL FILE ANALYZER

> **Analyze photos, videos, and literally any file — on every operating system.**
>
> A safe, cross-platform rebuild of the original Termux-only `analysis photo.sh`.
> Works on **Android (Termux), Windows, Linux (Kali / Ubuntu / Debian / Fedora / Arch / Alpine),
> macOS, and WSL** — with **zero required third-party Python packages**.

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
![Platforms](https://img.shields.io/badge/platform-Android%20%7C%20Windows%20%7C%20Linux%20%7C%20macOS-purple)
![Python](https://img.shields.io/badge/python-3.9%2B-blue)

---

## ✨ What It Analyzes

| Category | Details |
|---|---|
| 🖼️ **Photos** | JPEG, PNG, HEIC/HEIF, WebP, GIF, BMP, TIFF, RAW — dimensions, megapixels, EXIF, camera/lens, exposure/ISO, dates, GPS |
| 🎬 **Videos** | MP4, MOV, MKV, WebM, AVI, 3GP — container/brand, duration, resolution, frame rate, codecs, bitrate, audio streams, GPS if present |
| 🎵 **Audio** | MP3, M4A, WAV, FLAC, OGG — sample rate, channels, bit depth, codec, ID3/embedded links |
| 📄 **Any other file** | PDFs (pages/author/creator/encryption), ZIP/JAR/APK/DOCX (entries, Zip Slip check), TAR, JSON, XML/HTML/SVG, CSV, scripts, executables, SQLite, fonts, unknown binary |
| 🔐 **Safety & privacy** | SHA-256 + MD5 hashes, magic-byte vs extension mismatch, double extensions, executable detection, `curl \| bash` patterns, embedded URLs/emails, world-writable permissions, archive path traversal, GPS/serial/owner exposure |
| 🌍 **Location** | GPS coordinates, altitude, direction, Maps links, optional reverse-geocoding (**off by default**) |

---

## 🛡️ What Was Fixed From the Original `analysis photo.sh`

The original script was Termux-only and had several unsafe parts. All of them were removed:

| Original issue | Fix |
|---|---|
| `rm -rf "$PREFIX/opt/photoinfo" "$PREFIX/bin/photo"` — dangerous if `$PREFIX` is unset (could delete `/opt/photoinfo`, `/bin/photo`) | **Removed completely.** Installer never deletes anything. |
| `pkg update -y && pkg install ...` ran unconditionally | OS/package-manager detection; optional tools are best-effort; `--minimal` skips them. |
| Hardcoded `/data/data/com.termux/files/usr/bin/bash`, `$PREFIX`, `/sdcard/DCIM`, `SEARCH_DIRS` | Cross-platform OS detection (`platform_utils.py`), XDG / Windows / macOS / Termux folders, `ANALYZE_DIR` override. |
| `sleep 10` blind wait | Removed; storage setup only runs when needed in Termux. |
| **GPS coordinates sent to OpenStreetMap automatically** on every photo | **Privacy-first: online lookup is OFF by default.** Requires explicit `--online` and prints a warning before sending coordinates. |
| Crashed when `exiftool` was missing | Pure-Python EXIF/PNG/JPEG/WebP/MP4/WAV/TIFF parser built in; `exiftool` & `ffprobe` are optional enhancements. |
| Only photos/videos, media extensions only | Analyzing **any file** (documents, archives, scripts, binaries, data) with magic-byte detection. |
| No structured output | `--json` and `--report FILE.json` for scripts/automation. |
| Legacy ANSI-only output | Windows ANSI/UTF-8 console init + `NO_COLOR` / ASCII-safe fallback. |

---

## 📋 Supported Operating Systems

| OS | Install command | Notes |
|---|---|---|
| **Android (Termux)** | `bash install.sh` | Optionally installs `exiftool` + `ffmpeg` via `pkg` |
| **Kali / Ubuntu / Debian** | `bash install.sh` | `libimage-exiftool-perl`, `ffmpeg` (optional) |
| **Fedora / Arch / Alpine / openSUSE** | `bash install.sh` | `dnf` / `pacman` / `apk` / `zypper` |
| **macOS** | `bash install.sh` | Homebrew (optional) |
| **WSL** | `bash install.sh` | Linux path |
| **Windows 10/11** | `install.bat` or `install.ps1` | Python via winget hint, user PATH setup |
| **Any OS (Python 3.9+)** | `python3 bootstrap.py` | Pure-Python installer, no shell needed |

> One-line install on any POSIX system:
> ```bash
> curl -fsSL https://raw.githubusercontent.com/Anamol-yadav7061/anamol-file-analyzer/main/install.sh | bash
> ```
> PowerShell one-liner:
> ```powershell
> irm https://raw.githubusercontent.com/Anamol-yadav7061/anamol-file-analyzer/main/install.ps1 | iex
> ```

---

## 🚀 Installation

### Termux (Android)
```bash
pkg update -y && pkg install -y curl
curl -fsSL https://raw.githubusercontent.com/Anamol-yadav7061/anamol-file-analyzer/main/install.sh | bash
```
Or from a cloned repo: `bash install.sh`. When storage permission is requested, tap **Allow**.

### Kali Linux / Ubuntu / Other Linux
```bash
sudo apt update && sudo apt install -y git curl
curl -fsSL https://raw.githubusercontent.com/Anamol-yadav7061/anamol-file-analyzer/main/install.sh | bash
```

### Windows
```powershell
irm https://raw.githubusercontent.com/Anamol-yadav7061/anamol-file-analyzer/main/install.ps1 | iex
```
Or double-click / run `install.bat`. If Python is missing:
```powershell
winget install -e --id Python.Python.3.12
```
Tick **"Add Python to PATH"** when installing from python.org. Open a new terminal afterwards.

### macOS
```bash
curl -fsSL https://raw.githubusercontent.com/Anamol-yadav7061/anamol-file-analyzer/main/install.sh | bash
```

### Universal (any OS with Python 3.9+)
```bash
python3 bootstrap.py
```

### Manual / Developer
```bash
python3 -m pip install --upgrade .
# or editable
python3 -m pip install -e .
```

---

## 🎯 Usage

```bash
analyze                       # interactive mode; Enter picks from recent files
analyze <file-or-folder>      # analyze any file, or list a folder
analyze photo.jpg             # same command also works as: photo photo.jpg
analyze video.mp4             # video details, codecs, GPS
analyze report.pdf            # PDF metadata & encryption check
analyze archive.zip           # entries & Zip Slip check
analyze --all <folder>        # analyze every file in a folder
analyze --recent 20           # list 20 most recent files
analyze --json <file>         # machine-readable JSON output
analyze --report out.json     # save full report
analyze --online <file>       # opt-in GPS reverse-geocode (OFF by default)
analyze --media-only          # limit recent/folder scan to media
analyze --about               # OS, Python, optional tool status
analyze --help                # help
```

Installed command aliases: **`analyze`**, **`photo`** (original command name), **`fileinfo`**, **`anamol-analyze`**.
You can also run without installing: `python3 -m anamol_analyzer <path>`.

### Example output
```
== FILE: DCIM/Camera/IMG_20260101_120000.jpg ==
Name               IMG_20260101_120000.jpg
Type               JPEG image
Category           image
Size               3.4 MB
SHA256             a1b2c3...
-- DEVICE --
Make               Apple
Model              iPhone 15 Pro
-- SHOOTING SETTINGS --
ISO                64
Focal length       24 mm
-- GPS / LOCATION --
Latitude           28.613900
Longitude          77.209000
Google Maps        https://maps.google.com/?q=28.613900,77.209000
[*] Online address lookup is OFF (privacy). Use --online to resolve the address.
!! GPS coordinates embedded — remove location before sharing publicly
```

### Environment variables
| Variable | Purpose |
|---|---|
| `ANALYZE_DIR` | Extra folders to scan for recent files (`os.pathsep`-separated) |
| `NO_COLOR=1` | Disable colors |
| `NO_BANNER=1` | Hide banner |
| `FORCE_COLOR=1` | Colors even when piped |
| `ANAMOL_BASE_URL` | Custom mirror for one-line installers |

### Default recent-file folders
```
Android Termux : /sdcard/DCIM, /sdcard/Pictures, /sdcard/Download, /sdcard/Movies
Windows        : %USERPROFILE%\Pictures, Downloads, Desktop, Videos, Documents
macOS          : ~/Pictures, ~/Downloads, ~/Desktop, ~/Movies, ~/Documents
Linux / Kali   : XDG user dirs (Pictures, Downloads, Desktop, Videos, Documents)
```

---

## 🧩 Project Structure

```
anamol-file-analyzer/
├── bootstrap.py                 # Universal Python installer (safe, no rm -rf)
├── install.sh                   # POSIX installer (Termux / Linux / macOS / WSL)
├── install.bat                  # Windows CMD installer
├── install.ps1                  # Windows PowerShell installer
├── pyproject.toml               # Package + console commands (analyze, photo, fileinfo)
├── anamol_analyzer/
│   ├── __init__.py
│   ├── __main__.py              # python -m anamol_analyzer
│   ├── cli.py                   # CLI, interactive mode, reports, folder summary
│   ├── core.py                  # Magic detection, hashes, stats, flags, strings
│   ├── media.py                 # exiftool/ffprobe + pure-Python EXIF/PNG/JPEG/MP4/WAV
│   ├── archive.py               # ZIP/TAR/PDF/JSON/XML/CSV/text inspection
│   ├── platform_utils.py        # OS detection, folders, path resolution, recent files
│   └── theme.py                 # Cross-platform colors & banner
├── CHANGELOG.md
├── CONTRIBUTING.md
├── LICENSE                      # MIT
└── README.md
```

---

## 🛠️ Troubleshooting

| Problem | Fix |
|---|---|
| `analyze: command not found` | Open a new terminal, or run `python3 -m anamol_analyzer`; ensure `~/.local/bin` (Unix) or `%APPDATA%\Python\Python3xx\Scripts` (Windows) is on PATH |
| Fewer EXIF tags than expected | Install `exiftool` (`pkg install exiftool` / `sudo apt install libimage-exiftool-perl` / `winget install OliverM.SexiGear.ExifTool` / `brew install exiftool`) |
| No video codec/duration info | Install `ffmpeg` (provides `ffprobe`) |
| GPS address lookup fails | Requires `--online` and internet; raw coordinates are always shown offline |
| Colors / box characters broken on Windows | Use Windows Terminal / PowerShell 7, or `analyze --no-color` |
| Permission denied on some files | Run from a folder you own; the tool never modifies analyzed files |

### Uninstall
```bash
python3 bootstrap.py --uninstall
# or
python3 -m pip uninstall -y anamol-file-analyzer
```

---

## 📝 Credits

- Based on the original Termux `analysis photo.sh` (ANAMOL PHOTO INFO TOOL)
- Optional engines: [ExifTool](https://exiftool.org/), [FFprobe / FFmpeg](https://ffmpeg.org/)
- Reverse geocoding (opt-in only): [OpenStreetMap Nominatim](https://nominatim.openstreetmap.org/)

## 📄 License

[MIT](LICENSE) — free to use, modify, and share.

---

<div align="center">Made with 💎 for Termux, Windows, Linux & macOS</div>
