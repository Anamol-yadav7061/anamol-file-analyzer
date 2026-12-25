"""Media metadata: optional exiftool/ffprobe + zero-dependency pure-Python fallbacks."""

import json
import os
import shutil
import struct
import subprocess
import urllib.parse
import urllib.request

from . import platform_utils as P

UA = "AnamolFileAnalyzer/1.0 (+https://github.com/Anamol-yadav7061/anamol-file-analyzer)"

SECTIONS = [
    ("FILE", [("Name", "FileName"), ("Size", "FileSize"), ("Type", "FileType"),
              ("MIME", "MIMEType"), ("Dimensions", "ImageSize"),
              ("Megapixels", "Megapixels"), ("Duration", "Duration"),
              ("Frame rate", "VideoFrameRate"), ("Orientation", "Orientation")]),
    ("DEVICE", [("Make", "Make"), ("Model", "Model"), ("Lens", "LensModel"),
                ("Lens (alt)", "LensID"), ("Software", "Software"),
                ("Host", "HostComputer"), ("Owner", "OwnerName"),
                ("Serial no.", "SerialNumber"), ("Body serial", "BodySerialNumber")]),
    ("SHOOTING SETTINGS", [("Exposure", "ExposureTime"), ("Aperture", "FNumber"),
                           ("ISO", "ISO"), ("Focal length", "FocalLength"),
                           ("35mm equiv.", "FocalLengthIn35mmFormat"), ("Flash", "Flash"),
                           ("White balance", "WhiteBalance"), ("Program", "ExposureProgram"),
                           ("Metering", "MeteringMode")]),
    ("CAMERA / DEVICE STATE", [("Battery", "BatteryLevel"), ("Battery state", "BatteryState"),
                               ("Firmware", "FirmwareVersion"), ("Shutter count", "ShutterCount"),
                               ("Image count", "ImageCount"), ("Temperature", "CameraTemperature")]),
    ("DATE & TIME", [("Taken", "DateTimeOriginal"), ("Created", "CreateDate"),
                     ("Modified", "ModifyDate"), ("Time zone", "OffsetTimeOriginal"),
                     ("GPS time (UTC)", "GPSDateTime"), ("File modified", "FileModifyDate")]),
]


def has_exiftool():
    return shutil.which("exiftool") is not None


def has_ffprobe():
    return shutil.which("ffprobe") is not None


def exif_json(path, numeric=False):
    cmd = ["exiftool", "-j"] + (["-n"] if numeric else []) + [path]
    out = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
    try:
        data = json.loads(out.stdout)
        return data[0] if data else {}
    except (ValueError, IndexError):
        return {}


def all_tags(path):
    out = subprocess.run(["exiftool", "-a", "-u", "-G1", "-s", path],
                         capture_output=True, text=True, timeout=90)
    return [line for line in out.stdout.splitlines() if line.strip()]


def ffprobe_info(path):
    if not has_ffprobe():
        return None
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "quiet", "-print_format", "json",
             "-show_format", "-show_streams", path],
            capture_output=True, text=True, timeout=60)
        return json.loads(out.stdout) if out.stdout.strip() else None
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None


def _tiff_value(data, entry, base, endian):
    """entry = (tag, type, count, value_field_pos, value_or_offset)."""
    fmt = {1: "B", 2: "s", 3: "H", 4: "I", 5: "II", 7: "s", 9: "i", 10: "ii", 11: "f", 12: "d"}
    typ, count, val_pos, val = entry[1], entry[2], entry[3], entry[4]
    f = fmt.get(typ)
    if f is None or count > 1024:
        return None
    size = struct.calcsize(endian + f) * count
    off = base + val if size > 4 else val_pos
    if off + size > len(data):
        return None
    if typ in (2, 7):
        return data[off:off + count].decode("utf-8", "replace").rstrip("\x00 ")
    vals = list(struct.unpack(endian + f * count, data[off:off + size]))
    if typ in (5, 10):  # RATIONAL / SRATIONAL -> list of float values
        vals = [a / b if b else 0.0 for a, b in zip(vals[::2], vals[1::2])]
    return vals[0] if count == 1 else vals


def _read_ifd(data, offset, endian):
    if offset + 2 > len(data):
        return {}
    n = struct.unpack_from(endian + "H", data, offset)[0]
    tags = {}
    for i in range(min(n, 256)):
        pos = offset + 2 + i * 12
        if pos + 12 > len(data):
            break
        tag, typ, count, raw = struct.unpack_from(endian + "HHI4s", data, pos)
        tags[tag] = (tag, typ, count, pos + 8, struct.unpack(endian + "I", raw)[0])
    return tags


def parse_exif_tiff(data, tiff_offset):
    """Minimal pure-Python EXIF reader (IFD0 + ExifIFD + GPSIFD)."""
    if tiff_offset + 8 > len(data):
        return {}
    bo = data[tiff_offset:tiff_offset + 2]
    endian = "<" if bo == b"II" else ">" if bo == b"MM" else None
    if not endian or struct.unpack_from(endian + "H", data, tiff_offset + 2)[0] != 42:
        return {}
    ifd0_off = struct.unpack_from(endian + "I", data, tiff_offset + 4)[0]
    base = tiff_offset
    out = {}
    names = {
        0x010F: "Make", 0x0110: "Model", 0x0112: "Orientation",
        0x0131: "Software", 0x0132: "ModifyDate", 0x010E: "ImageDescription",
    }
    exif_names = {
        0x829A: "ExposureTime", 0x829D: "FNumber", 0x8827: "ISO",
        0x9003: "DateTimeOriginal", 0x920A: "FocalLength",
        0xA405: "FocalLengthIn35mmFormat", 0x9207: "MeteringMode",
        0x9209: "Flash", 0xA403: "WhiteBalance", 0x9004: "CreateDate",
    }
    for tag, e in _read_ifd(data, base + ifd0_off, endian).items():
        if tag in names:
            v = _tiff_value(data, e, base, endian)
            if v is not None:
                out[names[tag]] = v
        elif tag == 0x8769:  # ExifIFD pointer
            p = _tiff_value(data, e, base, endian)
            if isinstance(p, int):
                for t2, e2 in _read_ifd(data, base + p, endian).items():
                    if t2 in exif_names:
                        v = _tiff_value(data, e2, base, endian)
                        if v is not None:
                            out[exif_names[t2]] = v
        elif tag == 0x8825:  # GPSIFD pointer
            p = _tiff_value(data, e, base, endian)
            if isinstance(p, int):
                gps = {}
                for t2, e2 in _read_ifd(data, base + p, endian).items():
                    key = {1: "GPSLatitudeRef", 2: "GPSLatitude", 3: "GPSLongitudeRef",
                           4: "GPSLongitude", 5: "GPSAltitudeRef", 6: "GPSAltitude",
                           29: "GPSDateStamp"}.get(t2)
                    if key:
                        v = _tiff_value(data, e2, base, endian)
                        if v is not None:
                            gps[key] = v
                if gps.get("GPSLatitude") and gps.get("GPSLongitude"):
                    try:
                        lat = sum(v / (60 ** i) for i, v in enumerate(gps["GPSLatitude"]))
                        lon = sum(v / (60 ** i) for i, v in enumerate(gps["GPSLongitude"]))
                        if str(gps.get("GPSLatitudeRef", "N")).upper().startswith("S"):
                            lat = -lat
                        if str(gps.get("GPSLongitudeRef", "E")).upper().startswith("W"):
                            lon = -lon
                        out["GPSLatitude"] = round(lat, 7)
                        out["GPSLongitude"] = round(lon, 7)
                    except (TypeError, ZeroDivisionError):
                        pass
                if isinstance(gps.get("GPSAltitude"), (int, float)):
                    out["GPSAltitude"] = gps["GPSAltitude"]
    # normalize rationals like (1, 125) -> 0.008
    for k in ("ExposureTime", "FNumber", "FocalLength", "FocalLengthIn35mmFormat", "ShutterCount"):
        v = out.get(k)
        if isinstance(v, (tuple, list)) and len(v) == 2 and v[1]:
            out[k] = round(v[0] / v[1], 4)
    return out


def pure_python_media(path, head):
    """Basic dimensions / EXIF / duration without exiftool or ffprobe."""
    out = {}
    ext = os.path.splitext(path)[1].lower()

    if head.startswith(b"\x89PNG\r\n\x1a\n") and len(head) >= 24:
        w, h, depth, ctype = struct.unpack(">IIBB", head[16:26])
        out.update(ImageSize=f"{w}x{h}", Megapixels=round(w * h / 1e6, 2),
                   BitDepth=depth, ColorType={0: "Grayscale", 2: "RGB", 3: "Palette",
                                              4: "Gray+Alpha", 6: "RGBA"}.get(ctype, ctype))
        pos = 8
        while pos + 12 <= len(head):
            ln = struct.unpack_from(">I", head, pos)[0]
            kind = head[pos + 4:pos + 8]
            if kind == b"IDAT":
                break
            if kind in (b"tEXt", b"iTXt") and ln < 4096:
                chunk = head[pos + 8:pos + 8 + min(ln, 512)]
                key = chunk.split(b"\x00", 1)[0].decode("latin1", "replace")
                if key in ("Author", "Software", "Copyright", "Comment", "Title", "Creation Time", "GPS"):
                    out[key] = chunk.split(b"\x00", 1)[-1].decode("utf-8", "replace")[:200]
            pos += 12 + ln

    elif head.startswith(b"\xff\xd8\xff"):
        pos = 2
        while pos + 9 <= len(head):
            if head[pos] != 0xFF:
                pos += 1
                continue
            marker = head[pos + 1]
            if marker in (0xD8, 0xD9, 0x01) or 0xD0 <= marker <= 0xD7:
                pos += 2
                continue
            ln = struct.unpack_from(">H", head, pos + 2)[0]
            if ln < 2:
                break
            payload = head[pos + 4:pos + 2 + ln]
            if marker == 0xE1 and payload.startswith(b"Exif\x00\x00"):
                out.update(parse_exif_tiff(payload, 6))
            elif marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB):
                if len(payload) >= 5:
                    h, w = struct.unpack_from(">HH", payload, 1)
                    out.update(ImageSize=f"{w}x{h}", Megapixels=round(w * h / 1e6, 2))
                    break
            pos += 2 + ln

    elif head.startswith((b"GIF87a", b"GIF89a")) and len(head) >= 10:
        w, h = struct.unpack_from("<HH", head, 6)
        out.update(ImageSize=f"{w}x{h}", Megapixels=round(w * h / 1e6, 2))

    elif head.startswith(b"RIFF") and len(head) >= 30:
        form = head[8:12]
        if form == b"WEBP":
            if head[12:16] == b"VP8X" and len(head) >= 30:
                w = int.from_bytes(head[24:27], "little") + 1
                h = int.from_bytes(head[27:30], "little") + 1
                out.update(ImageSize=f"{w}x{h}", Megapixels=round(w * h / 1e6, 2))
            elif head[12:16] == b"VP8 " and len(head) >= 30:
                w, h = struct.unpack_from("<HH", head, 26)
                out.update(ImageSize=f"{w & 0x3FFF}x{h & 0x3FFF}")
        elif form == b"WAVE":
            pos = 12
            while pos + 8 <= len(head):
                cid = head[pos:pos + 4]
                ln = struct.unpack_from("<I", head, pos + 4)[0]
                if cid == b"fmt " and ln >= 16:
                    ch, rate, _, _, bits = struct.unpack_from("<HHIIH", head, pos + 8)
                    out.update(AudioChannels=ch, SampleRate=f"{rate} Hz", BitsPerSample=bits)
                    break
                pos += 8 + ln + (ln % 2)

    elif head[4:8] == b"ftyp":
        out["FTYPBrand"] = head[8:12].decode("latin1", "replace")
        pos = head.find(b"mvhd")
        if pos > 0 and pos + 28 <= len(head):
            ver = head[pos + 4]
            if ver == 0:
                ts, dur = struct.unpack_from(">II", head, pos + 16)
            else:
                ts, dur = struct.unpack_from(">IQ", head, pos + 24)
            if ts:
                secs = dur / ts
                out["Duration"] = f"{int(secs // 3600):02}:{int(secs % 3600 // 60):02}:{int(secs % 60):02}" if secs >= 3600 else f"{int(secs // 60):02}:{int(secs % 60):02}"
        pos = head.find(b"tkhd")
        if pos > 0 and pos + 84 <= len(head):
            w = struct.unpack_from(">I", head, pos + 80)[0] >> 16
            h = struct.unpack_from(">I", head, pos + 84)[0] >> 16
            if w and h:
                out["ImageSize"] = f"{w}x{h}"

    elif head.startswith((b"II*\x00", b"MM\x00*")):
        out.update(parse_exif_tiff(head, 0))

    if ext == "mp3" and not out:
        out["Note"] = "MP3 audio (install ffprobe/exiftool for bitrate, duration and ID3 tags)"
    return out


def collect(path, head):
    """Merge exiftool + ffprobe + pure-Python metadata into one dict (human + numeric)."""
    human, num, tags, engine = {}, {}, [], []
    if has_exiftool():
        try:
            human = exif_json(path, numeric=False)
            num = exif_json(path, numeric=True)
            tags = all_tags(path)
            engine.append("exiftool")
        except (OSError, subprocess.TimeoutExpired):
            pass
    if has_ffprobe():
        info = ffprobe_info(path)
        if info:
            fmt = info.get("format", {}) or {}
            streams = info.get("streams", []) or []
            if fmt.get("duration"):
                try:
                    secs = float(fmt["duration"])
                    human.setdefault("Duration", f"{int(secs // 3600):02}:{int(secs % 3600 // 60):02}:{int(secs % 60):02}" if secs >= 3600 else f"{int(secs // 60):02}:{int(secs % 60):02}")
                    num["DurationSeconds"] = secs
                except ValueError:
                    pass
            if fmt.get("bit_rate"):
                human.setdefault("Bitrate", f"{int(fmt['bit_rate']) // 1000} kbps")
            for s in streams:
                if s.get("codec_type") == "video" and "ImageSize" not in human and s.get("width"):
                    human["ImageSize"] = f"{s['width']}x{s.get('height', '?')}"
                    if s.get("avg_frame_rate") and "/" in s["avg_frame_rate"]:
                        human.setdefault("VideoFrameRate", s["avg_frame_rate"])
                elif s.get("codec_type") == "audio" and "AudioCodec" not in human:
                    human["AudioCodec"] = f"{s.get('codec_name', '?')} / {s.get('sample_rate', '?')} Hz / {s.get('channels', '?')} ch"
            engine.append("ffprobe")

    fallback = pure_python_media(path, head)
    merged = dict(fallback)
    merged.update({k: v for k, v in human.items() if v not in (None, "", [], {})})
    numeric = dict(merged)
    numeric.update({k: v for k, v in num.items() if isinstance(v, (int, float))})
    return {"human": merged, "numeric": numeric, "all_tags": tags, "engines": engine}


def has_gps(num):
    lat, lon = num.get("GPSLatitude"), num.get("GPSLongitude")
    return (isinstance(lat, (int, float)) and isinstance(lon, (int, float))
            and not (lat == 0 and lon == 0))


def reverse_geocode(lat, lon):
    """Opt-in ONLY: sends coordinates to OpenStreetMap Nominatim."""
    url = ("https://nominatim.openstreetmap.org/reverse?format=jsonv2&addressdetails=1"
           f"&zoom=18&accept-language=en&lat={lat}&lon={lon}")
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode("utf-8"))


def gps_links(lat, lon):
    return {
        "Google Maps": f"https://maps.google.com/?q={lat:.6f},{lon:.6f}",
        "OpenStreetMap": f"https://www.openstreetmap.org/?mlat={lat:.6f}&mlon={lon:.6f}#map=17/{lat:.6f}/{lon:.6f}",
    }
