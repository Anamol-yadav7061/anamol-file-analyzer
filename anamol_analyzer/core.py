"""Core analysis for ANY file — works with Python standard library only."""

import datetime
import hashlib
import mimetypes
import os
import re
import stat
import sys

from . import platform_utils as P

READ_LIMIT = 8 * 1024 * 1024  # first 8 MB is enough for header/magic/strings checks
URL_RE = re.compile(r"https?://[^\s\"'<>)\]]{4,300}", re.IGNORECASE)
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
SHELL_PIPE_RE = re.compile(r"(curl|wget|Invoke-WebRequest|irm|iwr)[^\n|]{0,200}\|\s*(bash|sh|zsh|iex|python)", re.IGNORECASE)

# magic prefix -> (label, category, extension family)
MAGIC = [
    (b"\x89PNG\r\n\x1a\n", "PNG image", "image", {"png"}),
    (b"\xff\xd8\xff", "JPEG image", "image", {"jpg", "jpeg", "jpe", "jfif"}),
    (b"GIF87a", "GIF image", "image", {"gif"}),
    (b"GIF89a", "GIF image", "image", {"gif"}),
    (b"RIFF", "RIFF container (WAV/AVI/WebP)", "media", {"wav", "avi", "webp"}),
    (b"%PDF-", "PDF document", "document", {"pdf"}),
    (b"%!PS", "PostScript", "document", {"ps", "eps"}),
    (b"\x1f\x8b", "GZIP archive", "archive", {"gz", "tgz"}),
    (b"BZh", "BZIP2 archive", "archive", {"bz2", "tbz2"}),
    (b"\xfd7zXZ\x00", "XZ archive", "archive", {"xz", "txz"}),
    (b"7z\xbc\xaf\x27\x1c", "7-Zip archive", "archive", {"7z"}),
    (b"Rar!\x1a\x07", "RAR archive", "archive", {"rar"}),
    (b"PK\x03\x04", "ZIP / Office / APK / JAR", "archive", {"zip", "apk", "jar", "docx", "xlsx", "pptx", "odt", "epub"}),
    (b"PK\x05\x06", "Empty ZIP archive", "archive", {"zip"}),
    (b"\x7fELF", "ELF executable (Linux/Android)", "executable", {"elf", "so", "bin", "out"}),
    (b"MZ", "PE executable (Windows EXE/DLL)", "executable", {"exe", "dll", "sys", "scr", "msi"}),
    (b"\xca\xfe\xba\xbe", "Mach-O / Java class / universal binary", "executable", {"class", "dylib", "app"}),
    (b"\xfe\xed\xfa\xce", "Mach-O 32-bit (macOS)", "executable", {"bin", "dylib"}),
    (b"\xfe\xed\xfa\xcf", "Mach-O 64-bit (macOS)", "executable", {"bin", "dylib"}),
    (b"SQLite format 3\x00", "SQLite database", "database", {"db", "sqlite", "sqlite3"}),
    (b"ID3", "MP3 with ID3 tags", "audio", {"mp3"}),
    (b"fLaC", "FLAC audio", "audio", {"flac"}),
    (b"OggS", "Ogg container (Vorbis/Opus)", "audio", {"ogg", "oga", "opus"}),
    (b"wOFF", "WOFF font", "font", {"woff"}),
    (b"wOF2", "WOFF2 font", "font", {"woff2"}),
    (b"\x00\x00\x01\x00", "ICO / CUR icon", "image", {"ico", "cur"}),
    (b"BM", "BMP image", "image", {"bmp"}),
    (b"II*\x00", "TIFF (little-endian)", "image", {"tif", "tiff", "dng"}),
    (b"MM\x00*", "TIFF (big-endian)", "image", {"tif", "tiff", "dng"}),
    (b"dexdump", "Android DEX", "executable", {"dex"}),
    (b"dex\n", "Android DEX", "executable", {"dex", "apk"}),
    (b"\x1a\x45\xdf\xa3", "Matroska / WebM (MKV/WEBM)", "video", {"mkv", "webm", "mka"}),
    (b"\x00\x00\x00\x18ftyp", "MP4 / MOV / HEIC", "media", {"mp4", "mov", "m4a", "m4v", "3gp", "heic", "heif"}),
    (b"\xff\xfb", "MP3 audio frame", "audio", {"mp3"}),
    (b"\xff\xf3", "MP3 audio frame", "audio", {"mp3"}),
    (b"\xff\xf2", "MP3 audio frame", "audio", {"mp3"}),
]


def _iso(ts):
    try:
        return datetime.datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S")
    except (OSError, ValueError, OverflowError):
        return None


def _perm_string(mode):
    s = "d" if stat.S_ISDIR(mode) else "l" if stat.S_ISLNK(mode) else "-"
    for bit in (stat.S_IRUSR, stat.S_IWUSR, stat.S_IXUSR,
                stat.S_IRGRP, stat.S_IWGRP, stat.S_IXGRP,
                stat.S_IROTH, stat.S_IWOTH, stat.S_IXOTH):
        s += "rwx"[0 if bit in (stat.S_IRUSR, stat.S_IRGRP, stat.S_IROTH) else
                   1 if bit in (stat.S_IWUSR, stat.S_IWGRP, stat.S_IWOTH) else 2] if mode & bit else "-"
    return s


def detect_magic(head, name=""):
    """Return (description, category, ext_family, ftyp_brand)."""
    brand = None
    if len(head) >= 12 and head[4:8] == b"ftyp":
        raw = head[8:12]
        brand = "".join(chr(b) if 32 <= b < 127 else "." for b in raw)
        if brand.startswith(("heic", "heix", "hevc", "hevx", "mif1", "msf1")):
            return ("HEIC/HEIF image (ISO Base Media)", "image", {"heic", "heif"}, brand)
        if brand.startswith("qt"):
            return ("QuickTime MOV video", "video", {"mov"}, brand)
        if brand.startswith(("mp41", "mp42", "isom", "iso2", "avc1", "dash", "msnv")):
            return ("MP4 / ISO Base Media (video/audio)", "video", {"mp4", "m4a", "m4v", "3gp"}, brand)
        return (f"ISO Base Media / MP4 family ({brand})", "media", {"mp4", "mov", "m4a", "heic"}, brand)

    for sig, label, cat, exts in MAGIC:
        if head.startswith(sig):
            if sig == b"RIFF" and len(head) >= 12:
                form = head[8:12]
                if form == b"WAVE":
                    return ("WAV audio (RIFF)", "audio", {"wav"}, None)
                if form == b"AVI ":
                    return ("AVI video (RIFF)", "video", {"avi"}, None)
                if form == b"WEBP":
                    return ("WebP image (RIFF)", "image", {"webp"}, None)
            if sig == b"MZ" and "dll" in name.lower():
                label = "PE DLL (Windows library)"
            return (label, cat, exts, None)

    if head.startswith((b"\xef\xbb\xbf", b"\xff\xfe", b"\xfe\xff")):
        return ("Text (BOM-marked)", "text", set(), None)
    sample = head[:512]
    if b"\x00" not in sample:
        try:
            sample.decode("utf-8")
            return ("Plain text / script / markup", "text", set(), None)
        except UnicodeDecodeError:
            pass
    return ("Unknown binary data", "binary", set(), None)


def _read_head(path, limit=READ_LIMIT):
    with open(path, "rb") as f:
        return f.read(limit)


def _text_preview(head, max_lines=8, max_chars=120):
    try:
        text = head.decode("utf-8", errors="replace")
    except Exception:
        return []
    lines = []
    for line in text.splitlines()[:max_lines]:
        clean = "".join(ch if ch.isprintable() else " " for ch in line)
        lines.append(clean[:max_chars])
    return lines


def _printable_strings(head, min_len=7, limit=24):
    out, cur = [], []
    for b in head[:256 * 1024]:
        if 32 <= b < 127:
            cur.append(chr(b))
        else:
            if len(cur) >= min_len:
                out.append("".join(cur))
            cur = []
    if len(cur) >= min_len:
        out.append("".join(cur))
    return out[:limit]


def analyze(path):
    """Return a structured dict describing ANY file (no external dependency)."""
    path = os.path.abspath(path)
    result = {
        "path": path,
        "display_path": P.display_path(path),
        "exists": os.path.exists(path),
        "is_dir": os.path.isdir(path),
        "name": os.path.basename(path),
        "extension": os.path.splitext(path)[1].lower().lstrip("."),
        "errors": [],
        "flags": [],
        "urls": [],
        "emails": [],
    }
    if not result["exists"]:
        result["errors"].append("File does not exist")
        return result

    st = os.stat(path)
    result["stat"] = {
        "size_bytes": st.st_size,
        "size_human": P.human_size(st.st_size),
        "permissions": _perm_string(st.st_mode) if not P.is_windows() else None,
        "modified": _iso(st.st_mtime),
        "accessed": _iso(st.st_atime),
        "created": _iso(getattr(st, "st_birthtime", st.st_ctime)),
        "mode": oct(stat.S_IMODE(st.st_mode)) if not P.is_windows() else None,
    }

    head = b""
    if not result["is_dir"]:
        try:
            head = _read_head(path)
        except OSError as e:
            result["errors"].append(f"Cannot read file: {e}")
            return result

    desc, category, family, brand = detect_magic(head, result["name"])
    guess, _ = mimetypes.guess_type(path)
    result["detected"] = {
        "magic": desc,
        "category": category,
        "extension_family": sorted(family),
        "ftyp_brand": brand,
        "mime_guess": guess,
        "shebang": None,
    }

    # hashes
    try:
        sha, md5 = hashlib.sha256(), hashlib.md5()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1024 * 1024), b""):
                sha.update(chunk)
                md5.update(chunk)
        result["hashes"] = {"sha256": sha.hexdigest(), "md5": md5.hexdigest()}
    except OSError as e:
        result["errors"].append(f"Hashing failed: {e}")

    if head.startswith(b"#!"):
        result["detected"]["shebang"] = head.splitlines()[0].decode("utf-8", "replace")[:200]
        result["detected"]["category"] = "script" if category in ("text", "binary") else category

    # printable strings + privacy / security indicators
    strings = _printable_strings(head)
    blob = "\n".join(strings)
    urls = sorted(set(URL_RE.findall(blob)))[:12]
    emails = sorted(set(EMAIL_RE.findall(blob)))[:12]
    result["urls"] = urls
    result["emails"] = emails
    result["preview"] = _text_preview(head) if category in ("text", "script") else []
    result["strings"] = strings[:16] if category in ("executable", "binary", "archive") else []

    # flags
    ext = result["extension"]
    if ext and family and ext not in family and category not in ("text", "binary"):
        result["flags"].append(f"Extension '.{ext}' does not match detected type ({desc}) — possible disguised file")
    if len(os.path.splitext(result["name"])[0].split(".")) >= 3 and ext in ("exe", "scr", "bat", "cmd", "ps1", "js", "vbs", "apk"):
        result["flags"].append("Double extension / executable-looking filename — treat with caution")
    if "shebang" in result["detected"] and result["detected"]["shebang"]:
        result["flags"].append(f"Executable script (shebang: {result['detected']['shebang']})")
    if category == "executable":
        result["flags"].append("Executable binary — do not run unless you trust its source")
    if SHELL_PIPE_RE.search(blob) or (result["preview"] and SHELL_PIPE_RE.search("\n".join(result["preview"]))):
        result["flags"].append("Script contains a piped download-and-execute pattern (curl/wget | bash/sh/iex)")
    if result["stat"]["permissions"] and result["stat"]["permissions"][-1] == "w":
        result["flags"].append("World-writable file permissions — other users can modify it")
    if urls:
        result["flags"].append(f"Contains {len(urls)} embedded URL(s) — check before sharing")
    if emails:
        result["flags"].append(f"Contains {len(emails)} email address(es) — personal data may be exposed")

    return result
