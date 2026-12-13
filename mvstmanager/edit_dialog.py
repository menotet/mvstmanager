"""項目の追加/編集ダイアログ"""
import threading
import tkinter as tk
from datetime import datetime
from tkinter import messagebox

import customtkinter as ctk

from .constants import ACQUISITIONS, STATUSES, TYPES
from .fetcher import fetch_page_info
from .i18n import canon, disp_list, t, tv


class EditDialog(ctk.CTkToplevel):
    def __init__(self, master, item: dict | None, on_ok, autofetch: bool = False):
        super().__init__(master)
        self.title(t("edit.title_edit") if item and item.get("id") else t("edit.title_add"))
        self.geometry("480x700")
        self.resizable(False, False)
        self.on_ok = on_ok
        self.item = item or {}
        self.transient(master)
        self.after(100, self.grab_set)

        self.grid_columnconfigure(1, weight=1)
        self.name = self._entry(0, t("f.name_req"), "name")
        self.vendor = self._entry(1, t("col.vendor"), "vendor")
        self.site = self._entry(2, t("col.site"), "site", placeholder=t("f.site_ph"))
        self.type = ctk.CTkSegmentedButton(self, values=disp_list(TYPES))
        self.type.set(tv(self.item.get("type", TYPES[0])))
        self._row(3, t("col.type"), self.type)
        self.cat_choices = master.category_choices()
        self.category = ctk.CTkComboBox(self, values=disp_list(self.cat_choices))
        self.category.set(tv(self.item.get("category", "")))
        self._row(4, t("col.category"), self.category)
        self.genre_choices = master.genre_choices()
        self.genre = ctk.CTkComboBox(self, values=disp_list(self.genre_choices))
        self.genre.set(tv(self.item.get("genre", "")))
        self._row(5, t("col.genre"), self.genre)
        self.acq = ctk.CTkSegmentedButton(self, values=disp_list(ACQUISITIONS))
        self.acq.set(tv(self.item.get("acquisition", ACQUISITIONS[0])))
        self._row(6, t("col.acquisition"), self.acq)
        self.status = ctk.CTkSegmentedButton(self, values=disp_list(STATUSES))
        self.status.set(tv(self.item.get("status", STATUSES[0])))
        self._row(7, t("col.status"), self.status)
        self.date = self._entry(8, t("col.purchase_date"), "purchase_date", placeholder=t("f.date_ph"))
        url_row = ctk.CTkFrame(self, fg_color="transparent")
        url_row.grid_columnconfigure(0, weight=1)
        self.url = ctk.CTkEntry(url_row, placeholder_text="https://...")
        self.url.insert(0, self.item.get("url", ""))
        self.url.grid(row=0, column=0, sticky="ew")
        self.fetch_btn = ctk.CTkButton(url_row, text=t("btn.fetch"), width=70, command=self.fetch_from_url)
        self.fetch_btn.grid(row=0, column=1, padx=(6, 0))
        self.fetch_msg = ctk.CTkLabel(url_row, text="", text_color="gray", anchor="w")
        self.fetch_msg.grid(row=1, column=0, columnspan=2, sticky="w")
        self._row(9, "URL", url_row)
        self.memo = ctk.CTkTextbox(self, height=130)
        self.memo.insert("1.0", self.item.get("memo", ""))
        self._row(10, t("col.memo"), self.memo)

        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=11, column=0, columnspan=2, pady=16)
        ctk.CTkButton(bar, text=t("btn.save"), width=100, command=self.submit).pack(side="left", padx=6)
        ctk.CTkButton(bar, text=t("btn.cancel"), width=100, fg_color="gray40",
                      hover_color="gray30", command=self.destroy).pack(side="left", padx=6)
        self.name.focus()
        # URL欄に貼り付けたら自動で取得 (空欄のみ反映)
        self.url.bind("<<Paste>>", lambda e: self.after(50, self.fetch_from_url), add="+")
        if autofetch:
            self.after(200, self.fetch_from_url)

    def _row(self, r, label, widget):
        ctk.CTkLabel(self, text=label).grid(row=r, column=0, padx=(16, 8), pady=8, sticky="ne")
        widget.grid(row=r, column=1, padx=(0, 16), pady=8, sticky="ew")

    def _entry(self, r, label, key, placeholder=""):
        e = ctk.CTkEntry(self, placeholder_text=placeholder)
        e.insert(0, self.item.get(key, ""))
        self._row(r, label, e)
        return e

    def fetch_from_url(self):
        url = self.url.get().strip()
        if not url:
            self.fetch_msg.configure(text=t("fetch.enter_url"))
            return
        self.fetch_btn.configure(state="disabled")
        self.fetch_msg.configure(text=t("fetch.running"))

        def work():
            try:
                result, err = fetch_page_info(url), None
            except Exception as e:  # noqa: BLE001
                result, err = None, e
            try:
                self.after(0, lambda: self._on_fetched(result, err))
            except (tk.TclError, RuntimeError):
                pass  # ダイアログが既に閉じられた

        threading.Thread(target=work, daemon=True).start()

    def _on_fetched(self, info, err):
        if not self.winfo_exists():
            return
        self.fetch_btn.configure(state="normal")
        if err or not info:
            self.fetch_msg.configure(text=t("fetch.fail", err=err))
            return
        filled = []
        # 入力済みの欄は上書きしない
        for key, widget in (("name", self.name), ("site", self.site)):
            if info[key] and not widget.get().strip():
                widget.insert(0, info[key])
                filled.append(key)
        if info["memo"] and not self.memo.get("1.0", "end").strip():
            self.memo.insert("1.0", info["memo"])
            filled.append("memo")
        self.fetch_msg.configure(
            text=t("fetch.ok") if filled else t("fetch.none"))

    def submit(self):
        name = self.name.get().strip()
        if not name:
            messagebox.showwarning(t("err.input"), t("err.name"), parent=self)
            return
        date = self.date.get().strip()
        if date:
            try:
                datetime.strptime(date, "%Y-%m-%d")
            except ValueError:
                messagebox.showwarning(t("err.input"), t("err.date"), parent=self)
                return
        url = self.url.get().strip()
        if url and not url.lower().startswith(("http://", "https://")):
            messagebox.showwarning(t("err.input"), t("err.url"), parent=self)
            return
        self.on_ok({
            "name": name, "vendor": self.vendor.get().strip(), "site": self.site.get().strip(),
            "type": canon(self.type.get(), TYPES), "category": canon(self.category.get().strip(), self.cat_choices),
            "genre": canon(self.genre.get().strip(), self.genre_choices),
            "acquisition": canon(self.acq.get(), ACQUISITIONS),
            "status": canon(self.status.get(), STATUSES), "purchase_date": date, "url": url,
            "memo": self.memo.get("1.0", "end").strip(),
        })
        self.destroy()
