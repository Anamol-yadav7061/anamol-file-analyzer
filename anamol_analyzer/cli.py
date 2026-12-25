"""ANAMOL FILE ANALYZER — command line & interactive interface."""

import argparse
import json
import os
import sys

from . import __version__, archive, core, media, platform_utils as P, theme as T

HELP = """analyze [path]                  Analyze a file, folder, or pick from recent files
analyze --all <folder>          Analyze every file in a folder
analyze --json [path]           Print machine-readable JSON
analyze --report FILE.json      Save JSON report to FILE.json
analyze --recent [N]            List N most recent files (default 12)
analyze --media-only            Limit folder/recent scan to photos, videos and audio
analyze --online                Allow GPS reverse-geocoding via OpenStreetMap (OFF by default)
analyze --no-color              Plain text output
analyze --no-banner             Hide banner
analyze --version / --about     Version / environment info

Env vars: ANALYZE_DIR, NO_COLOR, NO_BANNER, FORCE_COLOR
Aliases : photo, fileinfo, anamol-analyze
"""


def show_location(human, num, online):
    T.heading("GPS / LOCATION", "--")
    if not media.has_gps(num):
        T.warn("No GPS location stored in this file.")
        T.info("Messaging apps (WhatsApp, Telegram, Instagram) usually strip GPS data.")
        T.info("Camera photos taken with 'Location tags' ON still contain it.")
        return
    lat, lon = float(num["GPSLatitude"]), float(num["GPSLongitude"])
    T.row("Latitude", f"{lat:.6f}")
    T.row("Longitude", f"{lon:.6f}")
    if human.get("GPSPosition"):
        T.row("DMS", human["GPSPosition"])
    alt = num.get("GPSAltitude")
    if isinstance(alt, (int, float)):
        T.row("Altitude", f"{alt:.1f} m")
    if isinstance(num.get("GPSImgDirection"), (int, float)):
        T.row("Direction", f"{num['GPSImgDirection']:.0f} deg (camera facing)")
    if isinstance(num.get("GPSSpeed"), (int, float)):
        T.row("Speed", str(num["GPSSpeed"]))
    for label, url in media.gps_links(lat, lon).items():
        T.row(label, url)

    if not online:
        T.info("Online address lookup is OFF (privacy). Use --online to resolve the address.")
        return

    T.warn("PRIVACY NOTICE: --online sends exact GPS coordinates to OpenStreetMap Nominatim.")
    try:
        d = media.reverse_geocode(lat, lon)
        a = d.get("address", {}) or {}
        T.heading("RESOLVED ADDRESS", "--")
        if d.get("display_name"):
            T.row("Full address", d["display_name"])
        for label, v in [
            ("Place", a.get("amenity") or a.get("building") or a.get("shop") or a.get("tourism")),
            ("Road", a.get("road")), ("Area", a.get("neighbourhood") or a.get("suburb") or a.get("quarter")),
            ("City", a.get("city") or a.get("town") or a.get("village") or a.get("hamlet")),
            ("District", a.get("state_district") or a.get("county")),
            ("State", a.get("state")), ("Postcode", a.get("postcode")),
            ("Country", a.get("country")),
        ]:
            if v:
                T.row(label, v)
    except Exception:
        T.warn("Address lookup failed (no internet?). Coordinates above are still valid.")


def build_report(path, online=False):
    """Full structured analysis of one file."""
    data = core.analyze(path)
    if not data["exists"] or data["is_dir"]:
        return data

    try:
        with open(path, "rb") as f:
            head = f.read(core.READ_LIMIT)
    except OSError:
        head = b""

    m = media.collect(path, head)
    human, num = m["human"], m["numeric"]
    data["metadata"] = human
    data["gps_numeric"] = {k: v for k, v in num.items() if k.startswith("GPS")}
    data["geopoints"] = (
        {"latitude": float(num["GPSLatitude"]), "longitude": float(num["GPSLongitude"]),
         "links": media.gps_links(float(num["GPSLatitude"]), float(num["GPSLongitude"]))}
        if media.has_gps(num) else None
    )
    data["all_tags"] = m["all_tags"]
    data["engines"] = m["engines"]
    data["deep"] = archive.inspect(path, head, data["detected"]["category"])
    data["flags"] += data["deep"]["flags"]

    if online and data["geopoints"]:
        try:
            data["address"] = media.reverse_geocode(
                data["geopoints"]["latitude"], data["geopoints"]["longitude"])
        except Exception as e:
            data["errors"].append(f"Address lookup failed: {e}")

    sensitive = [k for k in human if k.lower() in
                 ("serialnumber", "bodyserialnumber", "ownername", "hostcomputer", "gpsposition")]
    if sensitive:
        data["flags"].append("Identifying metadata present: " + ", ".join(sensitive))
    if data["geopoints"]:
        data["flags"].append("GPS coordinates embedded — remove location before sharing publicly")
    return data


def print_report(d, online=False, show_tags=True):
    if not d["exists"]:
        T.warn("File not found: " + d["path"])
        return

    T.heading(f"FILE: {d['display_path']}", "==")
    T.row("Name", d["name"])
    T.row("Type", d["detected"]["magic"])
    T.row("Category", d["detected"]["category"])
    T.row("Extension", "." + d["extension"] if d["extension"] else "(none)")
    if d["detected"].get("mime_guess"):
        T.row("MIME guess", d["detected"]["mime_guess"])
    if d["detected"].get("ftyp_brand"):
        T.row("Brand", d["detected"]["ftyp_brand"])
    if d["detected"].get("shebang"):
        T.row("Shebang", d["detected"]["shebang"])
    st = d.get("stat", {})
    T.row("Size", st.get("size_human", "-"))
    T.row("Modified", st.get("modified", "-"))
    T.row("Created", st.get("created", "-"))
    T.row("Accessed", st.get("accessed", "-"))
    if st.get("permissions"):
        T.row("Permissions", f"{st['permissions']}  ({st.get('mode')})")
    for alg, val in d.get("hashes", {}).items():
        T.row(alg.upper(), val)

    if d.get("metadata"):
        for title, fields in media.SECTIONS:
            lines = [(label, d["metadata"][key]) for label, key in fields
                     if d["metadata"].get(key) not in (None, "", [], {})]
            if lines:
                T.heading(title, "--")
                for label, v in lines:
                    T.row(label, v)
        extra = {k: v for k, v in d["metadata"].items()
                 if k not in {key for _, fields in media.SECTIONS for _, key in fields}
                 and v not in (None, "", [], {})}
        if extra:
            T.heading("EXTRA MEDIA / HEADER INFO", "--")
            for k, v in list(extra.items())[:30]:
                T.row(k, str(v)[:160])

    if d.get("geopoints") or (d.get("gps_numeric") and "GPSLatitude" in d["gps_numeric"]):
        show_location(d["metadata"], d.get("gps_numeric", d["metadata"]), online)

    deep = d.get("deep", {})
    if deep.get("kind") or deep.get("details"):
        T.heading(f"DEEP INSPECTION: {deep.get('kind') or 'STRUCTURE'}", "--")
        for k, v in (deep.get("details") or {}).items():
            if v not in (None, "", [], {}):
                T.row(k, str(v)[:180])

    if d.get("urls") or d.get("emails"):
        T.heading("EXPOSED CONTACTS / LINKS", "--")
        for u in d["urls"]:
            T.row("URL", u[:180])
        for e in d["emails"]:
            T.row("Email", e[:180])

    if d.get("preview"):
        T.heading("TEXT PREVIEW", "--")
        for line in d["preview"]:
            print("  " + T.DIM + line + T.R)
    elif d.get("strings"):
        T.heading("PRINTABLE STRINGS", "--")
        for s in d["strings"]:
            print("  " + T.DIM + s[:180] + T.R)

    if show_tags and d.get("all_tags"):
        T.heading("ALL EXIFTOOL TAGS", "--")
        for line in d["all_tags"][:250]:
            print("  " + line[:220])

    if d.get("flags"):
        T.heading("FINDINGS / WARNINGS", "!!")
        for f in d["flags"]:
            T.warn(f)
    elif not d.get("errors"):
        T.ok("No suspicious indicators found.")
    for err in d.get("errors", []):
        T.warn(err)
    print()


def folder_summary(folder, media_only=False, all_files=False, limit=100, online=False):
    entries = []
    for root, dirs, files in os.walk(folder):
        dirs[:] = [d for d in dirs if not d.startswith(".")][:20]
        for name in files:
            if name.startswith("."):
                continue
            p = os.path.join(root, name)
            ext = os.path.splitext(name)[1].lower().lstrip(".")
            if media_only and ext not in P.MEDIA_EXTS:
                continue
            try:
                entries.append((os.path.getmtime(p), p))
            except OSError:
                pass
        if not all_files:
            break
    entries.sort(reverse=True)
    if not entries:
        T.warn("No files found in this folder.")
        return
    T.heading(f"FOLDER: {P.display_path(folder)} ({len(entries)} file(s))", "==")
    for _, p in entries[:limit]:
        ext = os.path.splitext(p)[1].lower().lstrip(".")
        d = build_report(p) if ext in P.MEDIA_EXTS else core.analyze(p)
        desc = d["detected"]["magic"][:32]
        gps = "GPS" if d.get("geopoints") else ""
        T.row(os.path.basename(p)[:32],
              f"{d.get('stat', {}).get('size_human', '?'):>10} | {desc:<32} | {gps}", 34)
    if len(entries) > limit:
        T.info(f"Showing first {limit} of {len(entries)} files. Use --limit N to see more.")
    if all_files:
        for _, p in entries[:limit]:
            print_report(build_report(p, online=online), online=online, show_tags=False)
    else:
        T.info("Enter a single file path to see its full details.")


def show_recent(limit=12, media_only=False):
    items = P.recent_files(limit=limit, media_only=media_only)
    T.heading(f"RECENT FILES ({len(items)})", "==")
    for i, p in enumerate(items, 1):
        try:
            sz = P.human_size(os.path.getsize(p))
        except OSError:
            sz = "?"
        print(f"  {T.G}[{i}]{T.R} {T.YE}{sz:>10}{T.R}  {P.display_path(p)}")
    return items


def pick_recent(media_only=False):
    T.info("Scanning recent files...")
    items = show_recent(12, media_only=media_only)
    if not items:
        T.warn("No files found. Type a path instead.")
        return None
    n = input(f"\n{T.CYAN}[?] Pick a number (1-{len(items)}) [1]: {T.G}").strip() or "1"
    print(T.R, end="")
    if n.isdigit() and 1 <= int(n) <= len(items):
        return items[int(n) - 1]
    T.warn("Invalid number")
    return None


def main(argv=None):
    T.init_console()
    raw = list(sys.argv[1:] if argv is None else argv)
    if "--no-color" in raw or os.environ.get("NO_COLOR"):
        os.environ["NO_COLOR"] = "1"
        T.init_console()

    p = argparse.ArgumentParser(prog="analyze", description="Analyze photos, videos and any file",
                                epilog=HELP, formatter_class=argparse.RawDescriptionHelpFormatter,
                                add_help=False)
    p.add_argument("path", nargs="?", default="")
    p.add_argument("-h", "--help", action="store_true")
    p.add_argument("--version", action="store_true")
    p.add_argument("--about", action="store_true")
    p.add_argument("--all", action="store_true")
    p.add_argument("--json", action="store_true")
    p.add_argument("--report", metavar="FILE.json")
    p.add_argument("--recent", nargs="?", const=12, type=int)
    p.add_argument("--media-only", action="store_true")
    p.add_argument("--online", action="store_true")
    p.add_argument("--limit", type=int, default=100)
    p.add_argument("--no-color", action="store_true")
    p.add_argument("--no-banner", action="store_true")
    a = p.parse_args(raw)
    if a.no_banner:
        os.environ["NO_BANNER"] = "1"

    if a.help:
        print(HELP)
        return 0
    if a.version:
        print(f"ANAMOL FILE ANALYZER {__version__} | {P.os_label()}")
        return 0
    if a.about:
        print(f"ANAMOL FILE ANALYZER {__version__}\nOS: {P.os_label()}\n"
              f"Python: {sys.version.split()[0]}\n"
              f"exiftool: {'yes' if media.has_exiftool() else 'no (pure-Python fallback)'}\n"
              f"ffprobe: {'yes' if media.has_ffprobe() else 'no (pure-Python fallback)'}\n"
              f"Search folders: {', '.join(P.search_dirs()) or '(none)'}")
        return 0
    if a.recent is not None:
        show_recent(a.recent, media_only=a.media_only)
        return 0

    def emit(path):
        d = build_report(path, online=a.online)
        if a.json:
            print(json.dumps(d, indent=2, ensure_ascii=False, default=str))
        else:
            print_report(d, online=a.online)
        if a.report:
            with open(a.report, "w", encoding="utf-8") as f:
                json.dump(d, f, indent=2, ensure_ascii=False, default=str)
            T.info(f"Report saved: {a.report}")
        return d

    pre = a.path
    if pre and not a.json and not a.all:
        path = P.resolve(pre)
        if path:
            T.banner()
            if os.path.isdir(path):
                folder_summary(path, media_only=a.media_only, online=a.online)
            else:
                emit(path)
            return 0
        T.warn("File not found: " + pre)
        return 1

    if pre and (a.json or a.all):
        path = P.resolve(pre)
        if not path:
            T.warn("File not found: " + pre)
            return 1
        if os.path.isdir(path):
            folder_summary(path, media_only=a.media_only, all_files=a.all,
                           limit=a.limit, online=a.online)
        else:
            emit(path)
        return 0

    try:
        while True:
            T.banner()
            raw_path = pre or input(f"{T.CYAN}[?] File / folder path (Enter = recent): {T.G}").strip()
            print(T.R, end="")
            pre = ""
            if not raw_path.strip():
                path = pick_recent(media_only=a.media_only)
            else:
                path = P.resolve(raw_path)
                if not path:
                    T.warn("File not found: " + raw_path.strip())
            if path:
                if os.path.isdir(path):
                    folder_summary(path, media_only=a.media_only, online=a.online)
                else:
                    emit(path)
            again = input(f"{T.CYAN}[?] Analyze another file? (y/n) [y]: {T.G}").strip().lower()
            print(T.R, end="")
            if again == "n":
                T.info("Done. Bye!")
                break
    except (KeyboardInterrupt, EOFError):
        print(f"\n{T.YE}[!] Cancelled.{T.R}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
