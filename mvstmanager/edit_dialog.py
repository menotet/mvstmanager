"""項目の追加/編集ダイアログ"""
import threading
import tkinter as tk
from datetime import datetime
from tkinter import messagebox

import customtkinter as ctk

from .constants import ACQUISITIONS, STATUSES, TYPES
from .fetcher import fetch_page_info


class EditDialog(ctk.CTkToplevel):
    def __init__(self, master, item: dict | None, on_ok, autofetch: bool = False):
        super().__init__(master)
        self.title("項目を編集" if item and item.get("id") else "項目を追加")
        self.geometry("480x700")
        self.resizable(False, False)
        self.on_ok = on_ok
        self.item = item or {}
        self.transient(master)
        self.after(100, self.grab_set)

        self.grid_columnconfigure(1, weight=1)
        self.name = self._entry(0, "名前 *", "name")
        self.vendor = self._entry(1, "メーカー", "vendor")
        self.site = self._entry(2, "管理サイト", "site", placeholder="例: Plugin Boutique / Splice")
        self.type = ctk.CTkSegmentedButton(self, values=TYPES)
        self.type.set(self.item.get("type", TYPES[0]))
        self._row(3, "種別", self.type)
        self.category = ctk.CTkComboBox(self, values=master.category_choices())
        self.category.set(self.item.get("category", ""))
        self._row(4, "カテゴリ", self.category)
        self.genre = ctk.CTkComboBox(self, values=master.genre_choices())
        self.genre.set(self.item.get("genre", ""))
        self._row(5, "音楽ジャンル", self.genre)
        self.acq = ctk.CTkSegmentedButton(self, values=ACQUISITIONS)
        self.acq.set(self.item.get("acquisition", ACQUISITIONS[0]))
        self._row(6, "入手", self.acq)
        self.status = ctk.CTkSegmentedButton(self, values=STATUSES)
        self.status.set(self.item.get("status", STATUSES[0]))
        self._row(7, "状態", self.status)
        self.date = self._entry(8, "購入日", "purchase_date", placeholder="YYYY-MM-DD")
        url_row = ctk.CTkFrame(self, fg_color="transparent")
        url_row.grid_columnconfigure(0, weight=1)
        self.url = ctk.CTkEntry(url_row, placeholder_text="https://...")
        self.url.insert(0, self.item.get("url", ""))
        self.url.grid(row=0, column=0, sticky="ew")
        self.fetch_btn = ctk.CTkButton(url_row, text="取得", width=60, command=self.fetch_from_url)
        self.fetch_btn.grid(row=0, column=1, padx=(6, 0))
        self.fetch_msg = ctk.CTkLabel(url_row, text="", text_color="gray", anchor="w")
        self.fetch_msg.grid(row=1, column=0, columnspan=2, sticky="w")
        self._row(9, "URL", url_row)
        self.memo = ctk.CTkTextbox(self, height=130)
        self.memo.insert("1.0", self.item.get("memo", ""))
        self._row(10, "メモ", self.memo)

        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=11, column=0, columnspan=2, pady=16)
        ctk.CTkButton(bar, text="保存", width=100, command=self.submit).pack(side="left", padx=6)
        ctk.CTkButton(bar, text="キャンセル", width=100, fg_color="gray40",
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
            self.fetch_msg.configure(text="URLを入力してください。")
            return
        self.fetch_btn.configure(state="disabled")
        self.fetch_msg.configure(text="取得中…")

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
            self.fetch_msg.configure(text=f"取得失敗: {err}")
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
            text="取得しました（空欄のみ反映）" if filled else "反映できる情報がないか、既に入力済みです。")

    def submit(self):
        name = self.name.get().strip()
        if not name:
            messagebox.showwarning("入力エラー", "名前は必須です。", parent=self)
            return
        date = self.date.get().strip()
        if date:
            try:
                datetime.strptime(date, "%Y-%m-%d")
            except ValueError:
                messagebox.showwarning("入力エラー", "購入日は YYYY-MM-DD 形式で入力してください。", parent=self)
                return
        url = self.url.get().strip()
        if url and not url.lower().startswith(("http://", "https://")):
            messagebox.showwarning("入力エラー", "URLは http:// または https:// で始めてください。", parent=self)
            return
        self.on_ok({
            "name": name, "vendor": self.vendor.get().strip(), "site": self.site.get().strip(),
            "type": self.type.get(), "category": self.category.get().strip(),
            "genre": self.genre.get().strip(),
            "acquisition": self.acq.get(),
            "status": self.status.get(), "purchase_date": date, "url": url,
            "memo": self.memo.get("1.0", "end").strip(),
        })
        self.destroy()
