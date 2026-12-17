"""Installed detection: folder scanning and name matching"""
import os
import re
import threading
import tkinter as tk
from pathlib import Path

SCAN_MAX_DEPTH = 6
SCAN_MAX_ENTRIES = 300_000
# Folders with these extensions are plugins themselves, so do not descend into them
SCAN_LEAF_DIR_SUFFIXES = {".vst3", ".vst", ".component", ".aaxplugin", ".app"}
DL_YES, DL_NO = "✔ Installed", "Not installed"  # Display translations live in i18n.py


def vst3_default_dirs() -> list[str]:
    """Standard VST3 install locations (only those that exist); the VST3 specification fixes them."""
    pf = os.environ.get("CommonProgramFiles", r"C:\Program Files\Common Files")
    pf86 = os.environ.get("CommonProgramFiles(x86)", r"C:\Program Files (x86)\Common Files")
    local = os.environ.get("LOCALAPPDATA", "")
    cands = [Path(pf) / "VST3", Path(pf86) / "VST3"]
    if local:
        cands.append(Path(local) / "Programs" / "Common" / "VST3")  # Per-user install location
    out: list[str] = []
    for c in cands:
        if c.is_dir() and str(c) not in out:
            out.append(str(c))
    return out


def norm_name(s: str) -> str:
    """Lowercase and strip symbols and whitespace for matching"""
    return re.sub(r"[\W_]+", "", s.lower())


def scan_folders(paths: list[str]) -> str:
    """Return the normalized file/folder names (without extensions) under the folders, newline-separated"""
    names: set[str] = set()
    stack = [(Path(p), 0) for p in paths]
    count = 0
    while stack and count < SCAN_MAX_ENTRIES:
        folder, depth = stack.pop()
        try:
            with os.scandir(folder) as it:
                for e in it:
                    count += 1
                    stem, suffix = os.path.splitext(e.name)
                    try:
                        is_dir = e.is_dir(follow_symlinks=False)
                    except OSError:
                        continue
                    keep_ext = is_dir and suffix.lower() not in SCAN_LEAF_DIR_SUFFIXES
                    n = norm_name(e.name if keep_ext else stem)
                    if n:
                        names.add(n)
                    if is_dir and suffix.lower() not in SCAN_LEAF_DIR_SUFFIXES and depth < SCAN_MAX_DEPTH:
                        stack.append((Path(e.path), depth + 1))
        except OSError:
            continue  # Skip folders without permission, vanished folders, etc.
    return "\n".join(names)


def scan_async(widget, paths: list[str], on_done):
    """Scan in the background and call on_done(blob) on the UI thread"""
    def work():
        blob = scan_folders(paths)
        try:
            widget.after(0, lambda: on_done(blob))
        except (tk.TclError, RuntimeError):
            pass  # Already closed
    threading.Thread(target=work, daemon=True).start()


def install_state(blob: str | None, name: str, vendor: str) -> str:
    """An empty string if blob is None (not scanned)"""
    if blob is None:
        return ""
    n, v = norm_name(name), norm_name(vendor)
    cands = {n}
    if v and n.startswith(v):
        cands.add(n[len(v):])  # "Vendor + product name" -> also match by product name alone
    return DL_YES if any(len(c) >= 3 and c in blob for c in cands) else DL_NO


def list_vst3_plugins(dirs: list[str], max_depth: int = 2) -> list[dict]:
    """List installed plugins from the standard VST3 folders.
    Plugins inside a vendor-named subfolder return the folder name as the vendor."""
    found: dict[str, dict] = {}
    for root in dirs:
        stack = [(Path(root), "", 0)]
        while stack:
            folder, vendor, depth = stack.pop()
            try:
                with os.scandir(folder) as it:
                    entries = list(it)
            except OSError:
                continue
            for e in entries:
                stem, suffix = os.path.splitext(e.name)
                if suffix.lower() == ".vst3":
                    found.setdefault(stem.lower(), {"name": stem, "vendor": vendor, "path": e.path})
                else:
                    try:
                        is_dir = e.is_dir(follow_symlinks=False)
                    except OSError:
                        continue
                    if is_dir and depth < max_depth:
                        stack.append((Path(e.path), vendor or e.name, depth + 1))
    return sorted(found.values(), key=lambda p: p["name"].lower())
