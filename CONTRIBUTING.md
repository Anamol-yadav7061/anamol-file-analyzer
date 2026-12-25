# Contributing

Contributions are welcome!

## Local setup
```bash
git clone https://github.com/Anamol-yadav7061/anamol-file-analyzer.git
cd anamol-file-analyzer
python3 -m pip install -e .
analyze --about
```

## Guidelines
- Keep `anamol_analyzer` **dependency-free** (Python 3.9+ standard library only). `exiftool`/`ffprobe` stay optional.
- Keep all OS-specific logic inside `anamol_analyzer/platform_utils.py`; never hardcode Termux, Windows, or `/sdcard` paths.
- Never add destructive file operations (`rm -rf`, overwriting analyzed files) to installers or the analyzer.
- Network calls must be opt-in and clearly disclosed (privacy first).
- Run the checks below before opening a PR.

## Quick checks
```bash
python3 -m compileall -q anamol_analyzer bootstrap.py
python3 -m anamol_analyzer --help
bash -n install.sh
```
