"""Update feature (standard library only)

Running from source: the update source is a git branch on GitHub (release channel = release branch,
beta channel = beta branch). An update is available if VERSION in mvstmanager/version.py on the branch is
newer than the local one. The update downloads the branch zip and replaces only the app code
(mvstmanager/ and main.py).

Running as an executable (PyInstaller): the update source is GitHub Releases. The release channel only sees
stable releases; the beta channel also sees pre-releases (newest wins). The release must carry an asset named
mvstmanager.exe. The running exe is renamed aside, the new one takes its place, and the app restarts.

Data (Documents/AudioCatalog) and config/ are left untouched either way.
"""
import hashlib
import io
import json
import os
import re
import shutil
import sys
import threading
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

from .constants import FROZEN, PROJECT_ROOT
from .version import CHANNELS, DEFAULT_CHANNEL, REPO, VERSION

TIMEOUT = 15
MAX_ZIP = 64 * 1024 * 1024
MAX_EXE = 256 * 1024 * 1024
EXE_ASSET = "mvstmanager.exe"
ALLOWED_HOSTS = ("github.com", "githubusercontent.com")  # download hosts (incl. their subdomains)
EXE_PATH = Path(sys.executable)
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
    """(latest version, whether an update is available)"""
    if FROZEN:
        rel = latest_release(channel)
        return rel["version"], parse_version(rel["version"]) > parse_version(VERSION)
    rv = remote_version(channel)
    return rv, parse_version(rv) > parse_version(VERSION)


def can_self_update() -> bool:
    """From source: the code folder exists. As an exe: the exe's folder is writable (the file is swapped)."""
    if FROZEN:
        return os.access(EXE_PATH.parent, os.W_OK)
    return (PROJECT_ROOT / APP_DIR).is_dir()


# ---------- GitHub Releases (executable build) ----------
def latest_release(channel: str) -> dict:
    """Newest usable release for the channel: {version, tag, url, size, sha256}"""
    data = json.loads(_get(f"https://api.github.com/repos/{REPO}/releases?per_page=30", 4 * 1024 * 1024))
    best = None
    for r in data:
        if r.get("draft") or (channel != "beta" and r.get("prerelease")):
            continue
        asset = next((a for a in r.get("assets", []) if a.get("name") == EXE_ASSET), None)
        if not asset:
            continue
        tag = r.get("tag_name", "")
        try:
            key = parse_version(tag)
        except UpdateError:
            continue
        if best is None or key > best[0]:
            digest = asset.get("digest") or ""
            best = (key, {"version": tag.lstrip("vV"), "tag": tag, "url": asset.get("browser_download_url", ""),
                          "size": asset.get("size", 0),
                          "sha256": digest.split(":", 1)[1].lower() if digest.startswith("sha256:") else ""})
    if best is None:
        raise UpdateError("no release with " + EXE_ASSET)
    return best[1]


def _host_ok(url: str) -> bool:
    m = re.match(r"^https://([^/:]+)(?::443)?/", url)
    return bool(m) and any(m.group(1) == h or m.group(1).endswith("." + h) for h in ALLOWED_HOSTS)


class _SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not _host_ok(newurl):
            raise UpdateError("redirect to an untrusted host")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _download(url: str, dest: Path, limit: int) -> str:
    """Download url to dest (https, GitHub hosts only). Returns the SHA-256 of what was written."""
    if not _host_ok(url):
        raise UpdateError("untrusted download URL")
    opener = urllib.request.build_opener(_SafeRedirect)
    req = urllib.request.Request(url, headers={"User-Agent": "mvstmanager-updater"})
    h, n = hashlib.sha256(), 0
    try:
        with opener.open(req, timeout=TIMEOUT) as r, open(dest, "wb") as f:
            while chunk := r.read(1024 * 256):
                n += len(chunk)
                if n > limit:
                    raise UpdateError("download too large")
                h.update(chunk)
                f.write(chunk)
    except urllib.error.HTTPError as e:
        raise UpdateError(f"HTTP {e.code}") from e
    except (urllib.error.URLError, OSError) as e:
        raise UpdateError(str(e)) from e
    return h.hexdigest()


def cleanup_old_exe():
    """Remove the previous exe left behind by an update (it could not be deleted while running)"""
    if FROZEN:
        try:
            EXE_PATH.with_name(EXE_PATH.name + ".old").unlink(missing_ok=True)
        except OSError:
            pass


def apply_release_update(channel: str) -> str:
    """Download the release exe, verify it, and swap it in. Returns the installed version."""
    rel = latest_release(channel)
    exe = EXE_PATH
    new, old = exe.with_name(exe.name + ".new"), exe.with_name(exe.name + ".old")
    try:
        got = _download(rel["url"], new, MAX_EXE)
        if rel["sha256"] and got != rel["sha256"]:
            raise UpdateError("checksum mismatch")
        if rel["size"] and new.stat().st_size != rel["size"]:
            raise UpdateError("size mismatch")
        with open(new, "rb") as f:
            if f.read(2) != b"MZ":
                raise UpdateError("downloaded file is not an executable")
        old.unlink(missing_ok=True)
        exe.rename(old)  # a running exe can be renamed but not overwritten
        try:
            new.rename(exe)
        except OSError:
            old.rename(exe)  # roll back
            raise
    except UpdateError:
        new.unlink(missing_ok=True)
        raise
    except OSError as e:
        new.unlink(missing_ok=True)
        raise UpdateError(f"update failed, kept previous version: {e}") from e
    return rel["version"]


def _safe_target(root: Path, rel: str) -> Path | None:
    p = (root / rel).resolve()
    try:
        p.relative_to(root.resolve())
    except ValueError:
        return None
    return p


def apply_update(channel: str, backup_dir: Path) -> str:
    """Install the latest version for the channel and return it (source: branch zip; exe: GitHub release)"""
    if not can_self_update():
        raise UpdateError("cannot update here (no write access)")
    if FROZEN:
        return apply_release_update(channel)
    return _apply_source_update(channel, backup_dir)


def _apply_source_update(channel: str, backup_dir: Path) -> str:
    """Download the branch zip and replace the code; restore the previous code on failure. Returns the installed version."""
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
