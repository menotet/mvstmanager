"""Regenerate the README screenshots with fictional demo data (your real data and settings are never touched).

    uv run --with pillow python tools/screenshots.py

Windows only. The windows are really drawn on screen for a moment, so do not touch the mouse while it runs.
"""
import ctypes
import json
import os
import sys
import tempfile
import tkinter as tk
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "images"
sys.path.insert(0, str(ROOT))

# Sandbox: a temp data folder and a temp config folder, set before the app modules are imported
tmp = Path(tempfile.mkdtemp(prefix="mvst_shots_"))
import mvstmanager.constants as c  # noqa: E402

c.DATA_DIR = tmp / "AudioCatalog"
c.DATA_FILE = c.DATA_DIR / "items.json"
c.BACKUP_DIR = c.DATA_DIR / "backups"
c.CONFIG_DIR = tmp / "config"
c.SETTINGS_FILE = c.CONFIG_DIR / "settings.json"
c.EULA_STATE_FILE = c.CONFIG_DIR / "eula.json"
c.LEGACY_SETTINGS_FILE = c.DATA_DIR / "legacy_settings.json"

from PIL import ImageGrab  # noqa: E402

ctypes.windll.shcore.SetProcessDpiAwareness(2)

# Fictional products only
D = [
    ("Aurora Synth", "Example Audio", "VST Instrument", "Synth", "House", "Purchased", "Owned", "2026-03-14", "https://example.com/aurora"),
    ("Nova Reverb", "Example Audio", "VST Effect", "Reverb", "Ambient", "Purchased", "Owned", "2026-03-14", "https://example.com/nova"),
    ("Tape Warmth", "Sample Labs", "VST Effect", "Saturation", "Lo-fi", "Limited-time free", "Owned", "2026-05-02", "https://example.com/tape"),
    ("Grand Keys", "Demo Instruments", "VST Instrument", "Piano", "Pop", "Purchased", "Owned", "2025-11-20", "https://example.com/keys"),
    ("Drum Kit Vol.1", "Sample Labs", "Sample", "Drums", "Rock", "Purchased", "Owned", "2026-01-08", "https://example.com/drums1"),
    ("Vocal Textures", "Sample Labs", "Sample", "Vocal", "Pop", "Free", "Owned", "2026-06-21", "https://example.com/vox"),
    ("Pulse Bass", "Demo Instruments", "VST Instrument", "Bass", "Techno", "Purchased", "Owned", "2026-02-27", "https://example.com/pulse"),
    ("Clean Compressor", "Example Audio", "VST Effect", "Compressor", "", "Purchased", "Owned", "2025-12-24", "https://example.com/comp"),
    ("Wide Chorus", "Demo Instruments", "VST Effect", "Chorus", "Synthwave", "Free", "Owned", "2026-04-09", "https://example.com/chorus"),
    ("Ambient Pads", "Sample Labs", "Sample", "Pad", "Ambient", "Purchased", "Wishlist", "", "https://example.com/pads"),
    ("Orchestra Strings", "Demo Instruments", "VST Instrument", "Strings", "Cinematic", "Purchased", "Wishlist", "", "https://example.com/strings"),
    ("Spring Delay", "Example Audio", "VST Effect", "Delay", "Dub", "Purchased", "Owned", "2026-08-15", "https://example.com/delay"),
]
INSTALLED = ["Aurora Synth", "Nova Reverb", "Grand Keys", "Pulse Bass", "Clean Compressor", "Spring Delay"]

vst = tmp / "VST3"
for n in INSTALLED:
    (vst / f"{n}.vst3").mkdir(parents=True)
c.DATA_DIR.mkdir(parents=True)
c.CONFIG_DIR.mkdir(parents=True)
items = [dict(zip(("name", "vendor", "type", "category", "genre", "acquisition", "status", "purchase_date", "url"), r),
              site="Example Store", bundle="", memo="") for r in D]
items[0]["memo"] = "Presets are in the user folder."
for i in items[:2]:
    i["bundle"] = "Example Bundle 2026"
c.DATA_FILE.write_text(json.dumps(items), encoding="utf-8")
c.SETTINGS_FILE.write_text(json.dumps({
    "lang": "ja", "theme": "light", "scan_vst3": False, "scan_paths": [str(vst)], "defaults_seeded": True,
    "columns": ["vendor", "type", "category", "genre", "status", "dl", "purchase_date"],
    "inspector": True}), encoding="utf-8")
c.EULA_STATE_FILE.write_text(json.dumps({"eula_accepted": True}), encoding="utf-8")

from mvstmanager.app import App  # noqa: E402
from mvstmanager.edit_dialog import EditDialog  # noqa: E402


def pump(app, ms=400):
    app.after(ms, app.quit)
    app.mainloop()


def frame_rect(win):
    """Exact on-screen rectangle of the top-level window, including its title bar and frame"""
    class RECT(ctypes.Structure):
        _fields_ = [("l", ctypes.c_long), ("t", ctypes.c_long), ("r", ctypes.c_long), ("b", ctypes.c_long)]
    hwnd = ctypes.windll.user32.GetParent(win.winfo_id())
    rc = RECT()
    ctypes.windll.dwmapi.DwmGetWindowAttribute(hwnd, 9, ctypes.byref(rc), ctypes.sizeof(rc))  # DWMWA_EXTENDED_FRAME_BOUNDS
    return rc.l, rc.t, rc.r, rc.b


def shot(win, name):
    # A plain white backdrop behind the window, so the rounded corners never show the desktop (or other windows)
    bd = tk.Toplevel(win)
    bd.overrideredirect(True)
    bd.geometry(f"{win.winfo_screenwidth()}x{win.winfo_screenheight()}+0+0")
    bd.configure(bg="#ffffff")
    bd.attributes("-topmost", True)
    bd.update()
    win.update_idletasks()
    win.lift()
    win.attributes("-topmost", True)
    pump(win, 500)
    img = ImageGrab.grab(bbox=frame_rect(win))
    bd.destroy()
    OUT.mkdir(parents=True, exist_ok=True)
    img.save(OUT / name)
    win.attributes("-topmost", False)
    print("saved", OUT / name)


app = App()
app.geometry("1280x620+60+60")
pump(app, 1500)  # first draw + scan
app.tree.selection_set(app.tree.get_children()[0])
app.tree.focus(app.tree.get_children()[0])
pump(app, 300)
shot(app, "main.png")

dlg = EditDialog(app, app.selected(), lambda d: None)
dlg.geometry("+200+90")
dlg.update()
shot(dlg, "edit.png")
dlg.destroy()
app.destroy()
