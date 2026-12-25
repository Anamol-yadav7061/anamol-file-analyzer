"""OS detection, cross-platform folders, path resolution and recent-file scanning."""

import os
import platform
import sys
import urllib.parse

MEDIA_EXTS = {
    # images
    "jpg", "jpeg", "png", "heic", "heif", "webp", "tif", "tiff", "dng",
    "gif", "bmp", "ico", "svg", "psd", "raw", "cr2", "nef", "arw",
    # video
    "mp4", "mov", "3gp", "mkv", "avi", "webm", "m4v", "wmv", "flv", "ts", "mpg", "mpeg",
    # audio
    "mp3", "m4a", "aac", "wav", "flac", "ogg", "opus", "aiff", "wma",
}


def is_termux():
    return "com.termux" in os.environ.get("PREFIX", "") or os.path.isdir("/data/data/com.termux")


def is_windows():
    return os.name == "nt" or platform.system() == "Windows"


def is_macos():
    return platform.system() == "Darwin"


def os_label():
    if is_termux():
        return "Android (Termux)"
    if is_windows():
        return "Windows"
    if is_macos():
        return "macOS"
    return platform.system() or "Linux"


def _xdg_dir(key, fallback):
    conf = os.path.expanduser("~/.config/user-dirs.dirs")
    try:
        with open(conf, encoding="utf-8") as f:
            for line in f:
                if line.startswith(key + "="):
                    val = line.split("=", 1)[1].strip().strip('"')
                    return os.path.expandvars(val.replace("$HOME", os.path.expanduser("~")))
    except OSError:
        pass
    return os.path.join(os.path.expanduser("~"), fallback)


def search_dirs():
    """Har OS ke natural folders + optional ANALYZE_DIR override."""
    dirs = []
    custom = os.environ.get("ANALYZE_DIR")
    if custom:
        dirs.extend(os.path.abspath(os.path.expanduser(p)) for p in custom.split(os.pathsep) if p)

    if is_termux():
        dirs += ["/sdcard/DCIM", "/sdcard/DCIM/Camera", "/sdcard/Pictures",
                 "/sdcard/Download", "/sdcard/Movies", "/sdcard/Documents"]
        shared = os.path.expanduser("~/storage/shared")
        if os.path.isdir(shared):
            dirs += [os.path.join(shared, n) for n in ("DCIM", "Pictures", "Download", "Movies")]
    elif is_windows():
        home = os.path.expanduser("~")
        dirs += [os.path.join(home, n) for n in ("Pictures", "Downloads", "Desktop", "Videos", "Documents")]
    elif is_macos():
        home = os.path.expanduser("~")
        dirs += [os.path.join(home, n) for n in ("Pictures", "Downloads", "Desktop", "Movies", "Documents")]
    else:
        dirs += [_xdg_dir("XDG_PICTURES_DIR", "Pictures"),
                 _xdg_dir("XDG_DOWNLOAD_DIR", "Downloads"),
                 _xdg_dir("XDG_DESKTOP_DIR", "Desktop"),
                 _xdg_dir("XDG_VIDEOS_DIR", "Videos"),
                 _xdg_dir("XDG_DOCUMENTS_DIR", "Documents"),
                 os.path.expanduser("~")]

    seen, out = set(), []
    for d in dirs:
        d = os.path.abspath(d)
        if d not in seen and os.path.isdir(d):
            seen.add(d)
            out.append(d)
    return out


def display_path(path):
    path = os.path.abspath(path)
    home = os.path.abspath(os.path.expanduser("~"))
    if path.startswith(home + os.sep):
        return "~" + path[len(home):]
    if path.startswith("/sdcard/"):
        return path[len("/sdcard/"):]
    return path


def resolve(raw):
    """User-diya path (file://, quotes, relative, basename) ko existing path mein badlo."""
    s = str(raw).strip().strip("'\"")
    if not s:
        return None
    if s.startswith("file://"):
        parsed = urllib.parse.urlparse(s)
        s = urllib.parse.unquote(parsed.path)
        if is_windows() and s.startswith("/") and len(s) > 2 and s[2] == ":":
            s = s[1:]
    s = os.path.expanduser(os.path.expandvars(s))
    if os.path.exists(s):
        return os.path.abspath(s)
    base = os.path.basename(s)
    for d in search_dirs():
        cand = os.path.join(d, s.lstrip("/\\"))
        if os.path.exists(cand):
            return os.path.abspath(cand)
        cand = os.path.join(d, base)
        if os.path.exists(cand):
            return os.path.abspath(cand)
    return None


def recent_files(limit=12, media_only=False):
    """Recent files across OS folders (max depth 3, hidden dirs skip)."""
    found = []
    seen = set()
    for base in search_dirs():
        depth = base.count(os.sep)
        for root, dirs, files in os.walk(base):
            if root.count(os.sep) - depth >= 3:
                dirs[:] = []
                continue
            dirs[:] = [d for d in dirs if not d.startswith(".") and d not in
                       ("node_modules", ".git", "__pycache__", "AppData", "Library")]
            for name in files:
                if name.startswith("."):
                    continue
                ext = os.path.splitext(name)[1].lower().lstrip(".")
                if media_only and ext not in MEDIA_EXTS:
                    continue
                p = os.path.join(root, name)
                if p in seen:
                    continue
                seen.add(p)
                try:
                    found.append((os.path.getmtime(p), p))
                except OSError:
                    pass
    found.sort(reverse=True)
    return [p for _, p in found[:limit]]


def human_size(n):
    n = float(n or 0)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n:.1f} {unit}" if unit != "B" else f"{int(n)} B"
        n /= 1024
