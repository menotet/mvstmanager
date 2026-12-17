"""Popup for choosing visible columns (stays open on click; the checks are always visible)"""
from tkinter import ttk

from .constants import COLUMNS
from .i18n import t
from .ui import Dialog


class ColumnsPopup(Dialog):
    def __init__(self, app, anchor=None):
        super().__init__(app, t("menu.columns"), "210x" + str(90 + 28 * len(COLUMNS)))
        self.bind("<Escape>", lambda e: self.destroy())
        body = ttk.Frame(self)
        body.pack(fill="both", expand=True, padx=14, pady=(12, 4))
        for key, _ in COLUMNS:
            cb = ttk.Checkbutton(body, text=t(f"col.{key}"),
                                 variable=app.col_vars[key] if key != "name" else None,
                                 command=app.apply_columns)
            if key == "name":
                cb.state(["selected", "disabled"])  # The name is always shown
            cb.pack(anchor="w", pady=2)
        ttk.Button(self, text=t("flt.close"), command=self.destroy).pack(pady=(0, 10))
        # Show right below the button (near the window's top-left when opened from the menu)
        self.update_idletasks()
        if anchor is not None:
            x, y = anchor.winfo_rootx(), anchor.winfo_rooty() + anchor.winfo_height() + 4
        else:
            x, y = app.winfo_rootx() + 40, app.winfo_rooty() + 40
        self.geometry(f"+{x}+{y}")
