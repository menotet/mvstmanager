"""Preferences dialog (theme, data folder, scan target folders)"""
import os
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, ttk

from .constants import DATA_DIR
from .i18n import t
from .scanner import vst3_default_dirs
from .settings import save_settings
from .ui import Choice, Dialog
from .values_dialog import ValuesDialog


class SettingsDialog(Dialog):
    def __init__(self, app):
        super().__init__(app, t("set.title"), "500x600")
        self.app = app
        self.columnconfigure(0, weight=1)
        self.columnconfigure(1, weight=1)

        ttk.Label(self, text=t("set.theme")).grid(row=0, column=0, padx=16, pady=(18, 8), sticky="w")
        names = {t(f"theme.{m}"): m for m in ("system", "light", "dark")}
        rev = {v: k for k, v in names.items()}
        seg = Choice(self, list(names), command=self._on_theme(names))
        seg.set(rev[app.settings.get("theme", "system")])
        seg.grid(row=0, column=1, padx=16, pady=(18, 8), sticky="e")

        ttk.Label(self, text=t("set.data")).grid(row=1, column=0, padx=16, pady=8, sticky="w")
        ttk.Button(self, text=t("set.open"), command=lambda: os.startfile(DATA_DIR)).grid(
            row=1, column=1, padx=16, sticky="e")
        ttk.Label(self, text=str(DATA_DIR), style="Muted.TLabel", wraplength=440, justify="left").grid(
            row=2, column=0, columnspan=2, padx=16, sticky="w")

        ttk.Label(self, text=t("set.values")).grid(row=8, column=0, padx=16, pady=8, sticky="w")
        ttk.Button(self, text=t("set.values_btn"), command=lambda: ValuesDialog(self.app)).grid(
            row=8, column=1, padx=16, sticky="e")

        self.vst3_var = tk.BooleanVar(value=app.settings.get("scan_vst3", True))
        ttk.Checkbutton(self, text=t("set.vst3"), variable=self.vst3_var, command=self._on_vst3).grid(
            row=3, column=0, columnspan=2, padx=16, pady=(4, 0), sticky="w")
        ttk.Label(self, text="\n".join(vst3_default_dirs()) or t("set.vst3_none"), style="Muted.TLabel",
                  justify="left", wraplength=440).grid(row=4, column=0, columnspan=2, padx=36, sticky="w")

        ttk.Label(self, text=t("set.scan")).grid(row=5, column=0, columnspan=2, padx=16, pady=(16, 4), sticky="w")
        self.paths_frame = ttk.Frame(self)
        self.paths_frame.grid(row=6, column=0, columnspan=2, padx=16, sticky="ew")
        self.paths_frame.columnconfigure(0, weight=1)

        bf = ttk.Frame(self)
        bf.grid(row=7, column=0, columnspan=2, padx=16, pady=8, sticky="w")
        ttk.Button(bf, text=t("set.add_folder"), command=self.add_folder).pack(side="left")
        ttk.Button(bf, text=t("set.rescan"), command=app.start_scan).pack(side="left", padx=8)
        self.render_paths()
        ttk.Label(self, text=t("set.backup")).grid(row=9, column=0, padx=16, pady=8, sticky="w")
        ttk.Button(self, text=t("set.backup_btn"), command=app.open_backup).grid(
            row=9, column=1, padx=16, sticky="e")

        ttk.Button(self, text=t("set.close"), command=self.destroy).grid(row=10, column=0, columnspan=2, pady=16)

    def _on_vst3(self):
        self.app.settings["scan_vst3"] = self.vst3_var.get()
        save_settings(self.app.settings)
        self.app.start_scan()

    def _on_theme(self, names):
        def cb(shown):
            self.app.set_theme(names[shown])
            self.destroy()
            self.app.after(60, self.app.open_settings)  # Reopen with the new colors
        return cb

    def render_paths(self):
        pf = self.paths_frame
        for w in pf.winfo_children():
            w.destroy()
        paths = self.app.settings.get("scan_paths", [])
        if not paths:
            ttk.Label(pf, text=t("set.scan_empty"), style="Muted.TLabel").grid(
                row=0, column=0, padx=8, pady=8, sticky="w")
        for r, p in enumerate(paths):
            ttk.Label(pf, text=p, wraplength=380, justify="left").grid(row=r, column=0, padx=8, pady=2, sticky="w")
            ttk.Button(pf, text="✕", width=3, command=lambda p=p: self.change(remove=p)).grid(
                row=r, column=1, padx=4, pady=2)

    def change(self, add=None, remove=None):
        paths = list(self.app.settings.get("scan_paths", []))
        if add and add not in paths:
            paths.append(add)
        if remove in paths:
            paths.remove(remove)
        self.app.settings["scan_paths"] = paths
        save_settings(self.app.settings)
        self.render_paths()
        self.app.start_scan()

    def add_folder(self):
        d = filedialog.askdirectory(parent=self)
        if d:
            self.change(add=str(Path(d)))
