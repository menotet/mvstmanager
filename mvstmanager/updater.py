"""Update feature (standard library only)

The update source is a git branch on GitHub: release channel = release branch, beta channel = beta branch.
An update is available if VERSION in mvstmanager/version.py on the branch is newer than the local one.
The update downloads the branch zip and replaces only the app code (mvstmanager/ and main.py).
Data (Documents/AudioCatalog) and config/ are left untouched.
"""
import io
import re
import shutil
import sys
import threading
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

from .constants import PROJECT_ROOT
from .version import CHANNELS, DEFAULT_CHANNEL, REPO, VERSION

TIMEOUT = 15
MAX_ZIP = 64 * 1024 * 1024
APP_DIR = "mvstmanager"
EXTRA_FILES = ("main.py", "pyproject.toml")


class UpdateError(Exception):
    pass


def parse_version(s: str) -> tuple:
    """Turn '1.2.3' or '1.2.3-beta.4' into a comparable tuple (a beta is older than the release with the same number)"""
    m = re.match(r"^\s*v?(\d+(?:\.\d+)*)(?:[-+.]?(?:beta|b)\.?(\d+)?)?\s*$", s or "", re.I)
    if not m:
        raise UpdateError(f"bad version: {s!r}")
    nums = tuple(int(x) for x in m.group(1).split("."))
    nums += (0,) * (4 - len(nums))
    is_beta = bool(re.search(r"(beta|b)", s, re.I))
    return nums, 0 if is_beta else 1, int(m.group(2) or 0)


def branch_of(channel: str) -> str:
    return CHANNELS.get(channel, CHANNELS[DEFAULT_CHANNEL])


def _get(url: str, limit: int) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "mvstmanager-updater"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            data = r.read(limit + 1)
    except urllib.error.HTTPError as e:
        raise UpdateError(f"HTTP {e.code}") from e
    except (urllib.error.URLError, OSError) as e:
        raise UpdateError(str(e)) from e
    if len(data) > limit:
        raise UpdateError("response too large")
    return data


def remote_version(channel: str) -> str:
    url = f"https://raw.githubusercontent.com/{REPO}/{branch_of(channel)}/{APP_DIR}/version.py"
    text = _get(url, 64 * 1024).decode("utf-8", "replace")
    m = re.search(r'^VERSION\s*=\s*["\']([^"\']+)["\']', text, re.M)
    if not m:
        raise UpdateError("version not found")
    return m.group(1)


def check(channel: str) -> tuple[str, bool]:
    """(version on the branch, whether an update is available)"""
    rv = remote_version(channel)
    return rv, parse_version(rv) > parse_version(VERSION)


def can_self_update() -> bool:
    """The code can be replaced only when running from source (not after freezing to an exe)"""
    return not getattr(sys, "frozen", False) and (PROJECT_ROOT / APP_DIR).is_dir()


def _safe_target(root: Path, rel: str) -> Path | None:
    p = (root / rel).resolve()
    try:
        p.relative_to(root.resolve())
    except ValueError:
        return None
    return p


def apply_update(channel: str, backup_dir: Path) -> str:
    """Download the branch zip and replace the code; restore the previous code on failure. Returns the installed version."""
    if not can_self_update():
        raise UpdateError("self-update is only available when running from source")
    url = f"https://github.com/{REPO}/archive/refs/heads/{branch_of(channel)}.zip"
    try:
        zf = zipfile.ZipFile(io.BytesIO(_get(url, MAX_ZIP)))
    except zipfile.BadZipFile as e:
        raise UpdateError("bad archive") from e
    names = [n for n in zf.namelist() if not n.endswith("/")]
    if not names:
        raise UpdateError("empty archive")
    top = names[0].split("/", 1)[0] + "/"
    wanted: dict[str, str] = {}  # name inside the zip -> path relative to PROJECT_ROOT
    for n in names:
        if not n.startswith(top):
            continue
        rel = n[len(top):]
        if "__pycache__" in rel or rel.endswith(".pyc"):
            continue
        if rel.startswith(APP_DIR + "/") or rel in EXTRA_FILES:
            wanted[n] = rel
    ver_name = next((n for n, r in wanted.items() if r == f"{APP_DIR}/version.py"), None)
    if ver_name is None or f"{APP_DIR}/__init__.py" not in wanted.values():
        raise UpdateError("archive does not contain the app")
    m = re.search(r'^VERSION\s*=\s*["\']([^"\']+)["\']', zf.read(ver_name).decode("utf-8"), re.M)
    new_version = m.group(1) if m else "?"

    # Back up the old code before replacing it
    if backup_dir.exists():
        shutil.rmtree(backup_dir)
    backup_dir.mkdir(parents=True)
    old_app = PROJECT_ROOT / APP_DIR
    shutil.copytree(old_app, backup_dir / APP_DIR, ignore=shutil.ignore_patterns("__pycache__"))
    for f in EXTRA_FILES:
        if (PROJECT_ROOT / f).is_file():
            shutil.copy2(PROJECT_ROOT / f, backup_dir / f)
    try:
        # Empty the code folder first so files absent from the new version do not linger
        for p in old_app.iterdir():
            if p.name == "__pycache__":
                continue
            shutil.rmtree(p) if p.is_dir() else p.unlink()
        for n, rel in wanted.items():
            dest = _safe_target(PROJECT_ROOT, rel)
            if dest is None:
                raise UpdateError("unsafe path in archive")
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(zf.read(n))
    except Exception as e:
        _restore(backup_dir)
        raise UpdateError(f"update failed, restored previous version: {e}") from e
    return new_version


def _restore(backup_dir: Path):
    old_app = PROJECT_ROOT / APP_DIR
    if old_app.exists():
        shutil.rmtree(old_app, ignore_errors=True)
    shutil.copytree(backup_dir / APP_DIR, old_app)
    for f in EXTRA_FILES:
        if (backup_dir / f).is_file():
            shutil.copy2(backup_dir / f, PROJECT_ROOT / f)


def run_async(fn, done, tk_root):
    """Run fn() in another thread and call done(result, error) on the Tk thread"""
    def work():
        try:
            res, err = fn(), None
        except UpdateError as e:
            res, err = None, str(e)
        except Exception as e:  # Never freeze the UI, even on unexpected errors
            res, err = None, f"{type(e).__name__}: {e}"
        try:
            tk_root.after(0, lambda: done(res, err))
        except (RuntimeError, Exception):
            pass
    threading.Thread(target=work, daemon=True).start()
