"""Cloud backup: Google account (Google Drive) or a sync folder

With either method, the app only handles a copy of items.json.
- google: sign in with the user's Google account and save to the app-specific area (appDataFolder).
- folder: copy into a sync folder such as OneDrive / Dropbox and leave the transfer to that sync app.
"""
import json
import os
import shutil
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from . import google_drive as gd
from .constants import DATA_FILE

BACKUP_SUBDIR = "AudioCatalog_Backup"
KEEP_DATED = 14  # Number of dated backups to keep
LATEST = "items_latest.json"


def google_available() -> bool:
    """Google Drive backup can be used only once an OAuth client is configured"""
    return gd.is_configured()


def mode(settings: dict) -> str:
    if not google_available():
        return "folder"
    return settings.get("backup_mode", "google")


def detect_sync_folders() -> list[tuple[str, str]]:
    """Sync folder candidates (name, path); only those that exist"""
    home = Path.home()
    cands = [("OneDrive", os.environ.get("OneDrive", "")),
             ("OneDrive", os.environ.get("OneDriveConsumer", "")),
             ("OneDrive", os.environ.get("OneDriveCommercial", "")),
             ("OneDrive", str(home / "OneDrive")),
             ("Dropbox", str(home / "Dropbox")),
             ("Google Drive", str(home / "Google Drive")),
             ("Google Drive", str(home / "My Drive")),
             ("iCloud Drive", str(home / "iCloudDrive"))]
    out: list[tuple[str, str]] = []
    for name, p in cands:
        if p and Path(p).is_dir() and all(p != q for _, q in out):
            out.append((name, p))
    return out


def backup_dir(settings: dict) -> Path | None:
    base = settings.get("backup_dir", "")
    return Path(base) / BACKUP_SUBDIR if base else None


def backup_ready(settings: dict) -> bool:
    """Whether the backup destination is ready"""
    if mode(settings) == "google":
        return gd.is_logged_in()
    return backup_dir(settings) is not None


def backup_now(settings: dict, src: Path = DATA_FILE) -> str:
    """Back up items.json. Raises OSError / GoogleError on failure. Returns a description of the destination."""
    if not src.exists():
        raise OSError("nothing to back up")
    return _backup_google(src) if mode(settings) == "google" else _backup_folder(settings, src)


def _dated_name() -> str:
    return f"items_{datetime.now():%Y%m%d}.json"


def _backup_google(src: Path) -> str:
    data = src.read_bytes()
    gd.upload(LATEST, data)
    gd.upload(_dated_name(), data)
    dated = sorted((f for f in gd.list_files("items_2")), key=lambda f: f["name"])
    for old in dated[:-KEEP_DATED]:
        gd.delete(old["id"])
    return "Google Drive"


def _backup_folder(settings: dict, src: Path) -> str:
    dest = backup_dir(settings)
    if not Path(settings["backup_dir"]).is_dir():
        raise OSError(f"folder not found: {settings['backup_dir']}")  # Do not create it by mistake on a detached sync drive etc.
    dest.mkdir(parents=True, exist_ok=True)
    tmp = dest / (LATEST + ".tmp")
    shutil.copy2(src, tmp)
    tmp.replace(dest / LATEST)  # Write by replacing so a half-written file is never visible while syncing
    shutil.copy2(src, dest / _dated_name())
    for old in sorted(dest.glob("items_2*.json"))[:-KEEP_DATED]:
        old.unlink(missing_ok=True)
    return str(dest)


# ---------- Restore ----------
@dataclass
class BackupEntry:
    label: str
    read: Callable[[], list[dict]]  # Return the list of items (raises on failure)


def parse_items(raw: bytes | str) -> list[dict]:
    data = json.loads(raw)
    items = data["items"] if isinstance(data, dict) else data
    if not isinstance(items, list):
        raise ValueError("invalid backup file")
    return items


def list_entries(settings: dict) -> list[BackupEntry]:
    """Backups that can be restored (newest first)"""
    if mode(settings) == "google":
        files = sorted(gd.list_files("items_"), key=lambda f: f["name"], reverse=True)
        return [BackupEntry(f"{f['name']}   ({f.get('modifiedTime', '')[:16].replace('T', ' ')})",
                            lambda fid=f["id"]: parse_items(gd.download(fid))) for f in files]
    d = backup_dir(settings)
    paths = sorted(d.glob("items_*.json"), reverse=True) if d and d.is_dir() else []
    return [BackupEntry(p.name, lambda p=p: parse_items(p.read_text(encoding="utf-8"))) for p in paths]
