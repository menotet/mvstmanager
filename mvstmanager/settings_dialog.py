"""環境設定ダイアログ(テーマ・データフォルダ・スキャン対象フォルダ)"""
import os
from pathlib import Path
from tkinter import filedialog

import customtkinter as ctk

from .constants import DATA_DIR
from .i18n import t
from .settings import save_settings


class SettingsDialog(ctk.CTkToplevel):
    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title(t("set.title"))
        self.geometry("480x460")
        self.resizable(False, False)
        self.transient(app)
        self.after(100, self.grab_set)
        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(self, text=t("set.theme")).grid(row=0, column=0, padx=16, pady=(20, 8), sticky="w")
        names = {t(f"theme.{m}"): m for m in ("system", "light", "dark")}
        rev = {v: k for k, v in names.items()}
        seg = ctk.CTkSegmentedButton(self, values=list(names), command=lambda v: app.set_theme(names[v]))
        seg.set(rev[app.settings.get("theme", "system")])
        seg.grid(row=0, column=1, padx=16, pady=(20, 8), sticky="e")

        ctk.CTkLabel(self, text=t("set.data")).grid(row=1, column=0, padx=16, pady=8, sticky="w")
        ctk.CTkButton(self, text=t("set.open"), width=80,
                      command=lambda: os.startfile(DATA_DIR)).grid(row=1, column=1, padx=16, sticky="e")
        ctk.CTkLabel(self, text=str(DATA_DIR), text_color="gray", wraplength=340,
                     justify="left").grid(row=2, column=0, columnspan=2, padx=16, sticky="w")

        ctk.CTkLabel(self, text=t("set.scan")).grid(
            row=3, column=0, columnspan=2, padx=16, pady=(16, 4), sticky="w")
        self.paths_frame = ctk.CTkFrame(self)
        self.paths_frame.grid(row=4, column=0, columnspan=2, padx=16, sticky="ew")
        self.paths_frame.grid_columnconfigure(0, weight=1)

        bf = ctk.CTkFrame(self, fg_color="transparent")
        bf.grid(row=5, column=0, columnspan=2, padx=16, pady=8, sticky="w")
        ctk.CTkButton(bf, text=t("set.add_folder"), width=130, command=self.add_folder).pack(side="left")
        ctk.CTkButton(bf, text=t("set.rescan"), width=100, command=app.start_scan).pack(side="left", padx=8)
        self.render_paths()
        ctk.CTkButton(self, text=t("set.close"), width=90, command=self.destroy).grid(
            row=6, column=0, columnspan=2, pady=16)

    def render_paths(self):
        pf = self.paths_frame
        for w in pf.winfo_children():
            w.destroy()
        paths = self.app.settings.get("scan_paths", [])
        if not paths:
            ctk.CTkLabel(pf, text=t("set.scan_empty"),
                         text_color="gray").grid(row=0, column=0, padx=8, pady=8, sticky="w")
        for r, p in enumerate(paths):
            ctk.CTkLabel(pf, text=p, anchor="w", wraplength=360, justify="left").grid(
                row=r, column=0, padx=8, pady=2, sticky="w")
            ctk.CTkButton(pf, text="✕", width=28, fg_color="gray40", hover_color="#962d22",
                          command=lambda p=p: self.change(remove=p)).grid(row=r, column=1, padx=4, pady=2)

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
