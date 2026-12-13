"""管理サイト(1URL)に紐づく複数製品の一括追加ダイアログ"""
from tkinter import messagebox

import customtkinter as ctk

from .constants import ACQUISITIONS, STATUSES, TYPES
from .page_parser import extract_product_names


class BulkAddDialog(ctk.CTkToplevel):
    """管理サイトのマイページ等を開いて見ながら、製品名を1行1件で貼り付けて登録する。
    共通項目(サイト・URL・メーカー・種別…)は全件に同じ値が入る。"""

    def __init__(self, master, on_ok, defaults: dict | None = None):
        super().__init__(master)
        d = defaults or {}
        self.on_ok = on_ok
        self.title("管理サイトから一括追加")
        self.geometry("520x720")
        self.resizable(False, False)
        self.transient(master)
        self.after(100, self.grab_set)
        self.grid_columnconfigure(1, weight=1)

        self.site = self._entry(0, "管理サイト *", d.get("site", ""), "例: iZotope My Products")
        self.url = self._entry(1, "URL", d.get("url", ""), "管理サイトのページURL https://...")
        self.vendor = self._entry(2, "メーカー", d.get("vendor", ""), "全件共通（空欄可）")
        self.type = ctk.CTkSegmentedButton(self, values=TYPES)
        self.type.set(d.get("type", TYPES[0]))
        self._row(3, "種別", self.type)
        self.category = ctk.CTkComboBox(self, values=master.category_choices())
        self.category.set(d.get("category", ""))
        self._row(4, "カテゴリ", self.category)
        self.genre = ctk.CTkComboBox(self, values=master.genre_choices())
        self.genre.set(d.get("genre", ""))
        self._row(5, "音楽ジャンル", self.genre)
        self.acq = ctk.CTkSegmentedButton(self, values=ACQUISITIONS)
        self.acq.set(d.get("acquisition", ACQUISITIONS[0]))
        self._row(6, "入手", self.acq)
        self.status = ctk.CTkSegmentedButton(self, values=STATUSES)
        self.status.set(d.get("status", STATUSES[0]))
        self._row(7, "状態", self.status)

        head = ctk.CTkFrame(self, fg_color="transparent")
        head.grid(row=8, column=0, columnspan=2, padx=16, sticky="ew")
        ctk.CTkLabel(head, text="製品名（1行に1件）*").pack(side="left")
        ctk.CTkButton(head, text="クリップボードのページから抽出", width=210,
                      command=self.paste_extract).pack(side="right")
        self.names = ctk.CTkTextbox(self, height=260)
        self.names.grid(row=9, column=0, columnspan=2, padx=16, pady=(4, 0), sticky="nsew")
        self.grid_rowconfigure(9, weight=1)
        self.hint = ctk.CTkLabel(self, text="管理サイトのページで全選択→コピー後、上のボタンで製品名を抽出できます。"
                                 "空行は無視。登録済み（名前+メーカーが同じ）はスキップします。",
                                 text_color="gray", wraplength=480, justify="left")
        self.hint.grid(row=10, column=0, columnspan=2, padx=16, pady=4, sticky="w")

        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=11, column=0, columnspan=2, pady=12)
        ctk.CTkButton(bar, text="追加", width=100, command=self.submit).pack(side="left", padx=6)
        ctk.CTkButton(bar, text="キャンセル", width=100, fg_color="gray40",
                      hover_color="gray30", command=self.destroy).pack(side="left", padx=6)
        self.site.focus()

    def _row(self, r, label, widget):
        ctk.CTkLabel(self, text=label).grid(row=r, column=0, padx=(16, 8), pady=6, sticky="e")
        widget.grid(row=r, column=1, padx=(0, 16), pady=6, sticky="ew")

    def _entry(self, r, label, value, placeholder):
        e = ctk.CTkEntry(self, placeholder_text=placeholder)
        e.insert(0, value)
        self._row(r, label, e)
        return e

    def paste_extract(self):
        try:
            text = self.clipboard_get()
        except Exception:  # noqa: BLE001  (空・非テキスト)
            messagebox.showinfo("抽出", "クリップボードにテキストがありません。", parent=self)
            return
        found = extract_product_names(text)
        have = {ln.strip() for ln in self.names.get("1.0", "end").splitlines()}
        new = [n for n in found if n not in have]
        if new:
            cur = self.names.get("1.0", "end").rstrip("\n")
            self.names.insert("end", ("\n" if cur else "") + "\n".join(new))
        self.hint.configure(text=f"{len(new)} 件を追加しました。不要な行は削除してから「追加」を押してください。"
                            if new else "新しい製品名の候補が見つかりませんでした。")

    def submit(self):
        site = self.site.get().strip()
        names = [ln.strip() for ln in self.names.get("1.0", "end").splitlines() if ln.strip()]
        if not site or not names:
            messagebox.showwarning("入力エラー", "管理サイトと製品名は必須です。", parent=self)
            return
        url = self.url.get().strip()
        if url and not url.lower().startswith(("http://", "https://")):
            messagebox.showwarning("入力エラー", "URLは http:// または https:// で始めてください。", parent=self)
            return
        common = {"site": site, "url": url, "vendor": self.vendor.get().strip(),
                  "type": self.type.get(), "category": self.category.get().strip(),
                  "genre": self.genre.get().strip(),
                  "acquisition": self.acq.get(), "status": self.status.get(),
                  "purchase_date": "", "memo": ""}
        if self.on_ok([{**common, "name": n} for n in names]):
            self.destroy()
