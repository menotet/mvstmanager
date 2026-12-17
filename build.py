"""Build a single-file Windows executable with PyInstaller.

    uv run --with pyinstaller python build.py

Output: dist/mvstmanager.exe
If config/google_oauth.json exists it is bundled, so users do not have to create their own Google OAuth
client. That file is never committed (see .gitignore), so only bundle credentials you intend to distribute.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main() -> int:
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onefile", "--windowed",
           "--name", "mvstmanager", str(ROOT / "main.py")]
    oauth = ROOT / "config" / "google_oauth.json"
    if oauth.is_file():
        cmd += ["--add-data", f"{oauth};config"]
        print("Bundling config/google_oauth.json")
    else:
        print("config/google_oauth.json not found: Google Drive backup will need the user's own client file")
    return subprocess.call(cmd, cwd=ROOT)


if __name__ == "__main__":
    raise SystemExit(main())
