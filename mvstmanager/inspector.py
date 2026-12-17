"""Right-hand panel showing the details of the item selected in the list"""
import tkinter as tk
import webbrowser
from tkinter import ttk

from .i18n import t, tv
from .ui import ScrollFrame, palette

# Fields listed in the details (empty fields are not shown)
DETAIL_KEYS = ["vendor", "site", "bundle", "type", "category", "genre", "acquisition", "status", "dl",
               "purchase_date", "url", "memo"]


class Inspector(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.sf = ScrollFrame(self, width=280, height=300)
        self.sf.pack(fill="both", expand=True)
        bar = ttk.Frame(self)
        bar.pack(fill="x", pady=(6, 0))
        self.edit_btn = ttk.Button(bar, text=t("btn.edit"), command=app.edit_item)
        self.edit_btn.pack(side="left")
        self.url_btn = ttk.Button(bar, text=t("btn.open_url"), command=app.open_url)
        self.url_btn.pack(side="left", padx=6)
        self.show(None)

    def show(self, item: dict | None):
        body = self.sf.body
        for w in body.winfo_children():
            w.destroy()
        state = "normal" if item else "disabled"
        self.edit_btn.configure(state=state)
        self.url_btn.configure(state="normal" if item and item["url"] else "disabled")
        if not item:
            ttk.Label(body, text=t("insp.empty"), style="Muted.TLabel", wraplength=260, justify="left").pack(
                anchor="w", padx=8, pady=12)
            return
        wrap = self.sf.canvas.winfo_width()
        wrap = max(wrap - 24, 200) if wrap > 1 else 260
        ttk.Label(body, text=item["name"], font=("Yu Gothic UI", 13, "bold"), wraplength=wrap,
                  justify="left").pack(anchor="w", padx=8, pady=(8, 6))
        for key in DETAIL_KEYS:
            value = self.app.cell(item, key)
            if not value:
                continue
            ttk.Label(body, text=t(f"col.{key}"), style="Muted.TLabel").pack(anchor="w", padx=8, pady=(6, 0))
            if key == "url":
                link = tk.Label(body, text=value, fg=palette()["sel"], bg=palette()["bg"], cursor="hand2",
                                wraplength=wrap, justify="left", font=("Yu Gothic UI", 10, "underline"))
                link.pack(anchor="w", padx=8)
                link.bind("<Button-1>", lambda e, u=value: webbrowser.open(u))
            else:
                ttk.Label(body, text=tv(value), wraplength=wrap, justify="left").pack(anchor="w", padx=8)
