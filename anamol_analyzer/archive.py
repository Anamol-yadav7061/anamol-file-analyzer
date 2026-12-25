"""Deep inspection for archives, documents, structured data and text (stdlib only)."""

import csv
import io
import json
import os
import re
import tarfile
import xml.etree.ElementTree as ET
import zipfile

READ_LIMIT = 8 * 1024 * 1024


def inspect(path, head, category):
    """Return {'kind': str, 'details': dict, 'flags': list[str]}."""
    out = {"kind": None, "details": {}, "flags": []}
    ext = os.path.splitext(path)[1].lower()

    try:
        if zipfile.is_zipfile(path):
            with zipfile.ZipFile(path) as z:
                infos = z.infolist()
                bad = [i.filename for i in infos
                       if i.filename.startswith(("/", "\\")) or ".." in i.filename.replace("\\", "/").split("/")]
                enc = [i.filename for i in infos if i.flag_bits & 0x1]
                kind = "APK package" if any(i.filename == "AndroidManifest.xml" for i in infos) else \
                       "Office / OpenDocument package" if ext in (".docx", ".xlsx", ".pptx", ".odt", ".ods", ".odp") else \
                       "JAR / Java archive" if ext in (".jar", ".war") else "ZIP archive"
                out["kind"] = kind
                out["details"] = {
                    "Entries": len(infos),
                    "Compressed": sum(i.compress_size for i in infos),
                    "Uncompressed": sum(i.file_size for i in infos),
                    "First entries": ", ".join(i.filename for i in infos[:12]),
                }
                if bad:
                    out["flags"].append(f"Archive contains {len(bad)} path-traversal / absolute entry name(s) (Zip Slip risk)")
                if enc:
                    out["flags"].append(f"{len(enc)} encrypted entry/entries — content cannot be inspected")
            return out

        if tarfile.is_tarfile(path):
            with tarfile.open(path, "r:*") as t:
                members = t.getmembers()
                bad = [m.name for m in members
                       if m.name.startswith(("/", "\\")) or ".." in m.name.replace("\\", "/").split("/")]
                out["kind"] = "TAR archive"
                out["details"] = {
                    "Entries": len(members),
                    "Uncompressed": sum(m.size for m in members),
                    "First entries": ", ".join(m.name for m in members[:12]),
                }
                if bad:
                    out["flags"].append(f"Archive contains {len(bad)} path-traversal / absolute entry name(s)")
            return out

        if head.startswith(b"%PDF-"):
            version = head[:12].decode("latin1", "replace").strip()
            text = head.decode("latin1", "replace")
            pages = len(re.findall(r"/Type\s*/Page\b", text))
            meta = {}
            for key in ("Title", "Author", "Creator", "Producer", "CreationDate", "ModDate"):
                m = re.search(r"/" + key + r"\s*\(([^)]{0,200})\)", text)
                if m:
                    meta[key] = m.group(1)
            out["kind"] = "PDF document"
            out["details"] = {"Version": version, "Pages (approx)": pages or None}
            out["details"].update(meta)
            if "/Encrypt" in text[:READ_LIMIT]:
                out["flags"].append("PDF appears to be encrypted / password-protected")
            return out

        if category in ("text", "script"):
            text = head.decode("utf-8", errors="replace")
            lines = text.splitlines()
            out["details"]["Lines (first 8 MB)"] = len(lines)
            out["details"]["Encoding"] = "UTF-8" if not head.startswith((b"\xff\xfe", b"\xfe\xff")) else "UTF-16"
            if ext == ".json":
                try:
                    with open(path, encoding="utf-8", errors="replace") as f:
                        data = json.load(f)
                    out["kind"] = "JSON data"
                    out["details"]["Root type"] = type(data).__name__
                    if isinstance(data, dict):
                        out["details"]["Top-level keys"] = ", ".join(str(k) for k in list(data)[:20])
                    elif isinstance(data, list):
                        out["details"]["Items"] = len(data)
                except (ValueError, OSError):
                    out["kind"] = "JSON (invalid or truncated)"
            elif ext in (".xml", ".svg", ".html", ".htm", ".plist"):
                try:
                    root = ET.fromstring(text[:READ_LIMIT])
                    out["kind"] = f"{ext.lstrip('.').upper()} / XML document"
                    out["details"]["Root element"] = root.tag
                    out["details"]["Direct children"] = len(list(root))
                except ET.ParseError:
                    out["kind"] = "HTML / XML document"
            elif ext == ".csv":
                try:
                    reader = csv.reader(io.StringIO(text))
                    header = next(reader, [])
                    rows = sum(1 for _ in reader)
                    out["kind"] = "CSV table"
                    out["details"]["Columns"] = ", ".join(header[:15])
                    out["details"]["Data rows (first 8 MB)"] = rows
                except csv.Error:
                    pass
            else:
                out["kind"] = "Shell / Python script" if text.startswith("#!") else "Text file"
            return out
    except (OSError, ValueError, zipfile.BadZipFile, tarfile.TarError, ET.ParseError, csv.Error) as e:
        out["flags"].append(f"Deep inspection skipped: {e}")
    return out
