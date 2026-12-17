"""Checkbox-style filter list popup"""
import tkinter as tk
from tkinter import ttk

from .constants import ACQUISITIONS, STATUSES, TYPES
from .i18n import t, tv
from .scanner import DL_NO, DL_YES
from .ui import Dialog, ScrollFrame

# key, heading (values of None are collected dynamically from the items)
SECTIONS = [
    ("type", "種別", TYPES),
    ("bundle", "バンドル", None),
    ("category", "カテゴリ", None),
    ("genre", "音楽ジャンル", None),
    ("acquisition", "入手", ACQUISITIONS),
    ("status", "状態", STATUSES),
    ("dl", "導入", [DL_YES, DL_NO]),
    ("vendor", "メーカー", None),
]


class FilterPopup(Dialog):
    def __init__(self, app, anchor, on_change):
        super().__init__(app, t("flt.title"), "280x520")
        self.app, self.on_change = app, on_change
        self.bind("<Escape>", lambda e: self.destroy())
        self.vars: dict[tuple[str, str], tk.BooleanVar] = {}

        sf = ScrollFrame(self, width=250, height=420)
        sf.pack(fill="both", expand=True, padx=8, pady=(8, 0))
        body = sf.body
        for key, label, values in SECTIONS:
            if key == "dl" and app.scan_blob is None:
                continue  # Cannot filter by install state before a scan
            if values is None:
                values = sorted({i[key] for i in app.store.items}, key=str.lower)
            if not values:
                continue
            ttk.Label(body, text=t(f"col.{key}"), font=("Yu Gothic UI", 10, "bold")).pack(anchor="w", pady=(8, 2))
            for v in values:
                var = tk.BooleanVar(value=v in app.filters[key])
                self.vars[(key, v)] = var
                ttk.Checkbutton(body, text=tv(v) or t("flt.empty"), variable=var,
                                command=self.apply).pack(anchor="w", padx=8, pady=1)

        bar = ttk.Frame(self)
        bar.pack(fill="x", padx=8, pady=8)
        ttk.Button(bar, text=t("flt.clear"), command=self.clear).pack(side="left")
        ttk.Button(bar, text=t("flt.close"), command=self.destroy).pack(side="right")

        # Show right below the button
        self.update_idletasks()
        self.geometry(f"+{anchor.winfo_rootx()}+{anchor.winfo_rooty() + anchor.winfo_height() + 4}")

    def apply(self):
        for key, _, _ in SECTIONS:
            self.app.filters[key] = {v for (k, v), var in self.vars.items() if k == key and var.get()}
        self.on_change()

    def clear(self):
        for var in self.vars.values():
            var.set(False)
        self.apply()
