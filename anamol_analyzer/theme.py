"""Cross-platform terminal colors, banner and section printing."""

import os
import shutil
import sys

R = B = G = RED = CYAN = YE = DIM = ""
UNICODE = True
PLAIN = False


def init_console():
    global R, B, G, RED, CYAN, YE, DIM, UNICODE, PLAIN
    PLAIN = bool(os.environ.get("NO_COLOR")) or os.environ.get("TERM") == "dumb"

    if os.name == "nt":
        try:
            import ctypes
            k = ctypes.windll.kernel32
            h = k.GetStdHandle(-11)
            mode = ctypes.c_uint32()
            if k.GetConsoleMode(h, ctypes.byref(mode)):
                k.SetConsoleMode(h, mode.value | 0x0004)  # ENABLE_VIRTUAL_TERMINAL_PROCESSING
        except Exception:
            PLAIN = True

    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

    enc = (getattr(sys.stdout, "encoding", None) or "utf-8").lower()
    if "utf" not in enc and "65001" not in enc:
        UNICODE = False
        PLAIN = True
    if not sys.stdout.isatty() and os.environ.get("FORCE_COLOR") != "1":
        PLAIN = True

    if PLAIN:
        R = B = G = RED = CYAN = YE = DIM = ""
    else:
        R, B, G, RED = "\033[0m", "\033[1m", "\033[92m", "\033[91m"
        CYAN, YE, DIM = "\033[96m", "\033[93m", "\033[90m"

    if not UNICODE:
        PLAIN = True


def icon(emoji, replacement=""):
    """Emoji sirf tab jab console Unicode support kare."""
    return emoji if UNICODE and not PLAIN else replacement


def banner():
    if PLAIN or os.environ.get("NO_BANNER") == "1":
        return
    width = max(34, min(58, shutil.get_terminal_size().columns - 2))
    line = "=" * width
    title = " ANAMOL FILE ANALYZER "
    pad = max(0, (width - len(title)) // 2)
    print(f"\n{CYAN}{B}{line}")
    print(" " * pad + title + R)
    print(f"{CYAN}{B}{line}{R}\n")


def heading(title, symbol="=="):
    s = icon(symbol, "+")
    print(f"\n{G}{B}{s} {title} {s}{R}")


def row(label, value, label_width=18):
    print(f"  {CYAN}{str(label):<{label_width}}{R} {YE}{value}{R}")


def warn(msg):
    print(f"  {RED}{icon('[!]', '!')} {msg}{R}")


def info(msg):
    print(f"  {CYAN}{icon('[*]', '*')} {msg}{R}")


def ok(msg):
    print(f"  {G}{msg}{R}")
