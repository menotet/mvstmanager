"""管理サイト(1URL)に紐づく複数製品の一括追加ダイアログ"""
from tkinter import messagebox

import customtkinter as ctk

from .constants import ACQUISITIONS, STATUSES, TYPES
from .i18n import canon, disp_list, t, tv
from .page_parser import extract_product_names


class BulkAddDialog(ctk.CTkToplevel):
    """管理サイトのマイページ等を開いて見ながら、製品名を1行1件で貼り付けて登録する。
    共通項目(サイト・URL・メーカー・種別…)は全件に同じ値が入る。"""

    def __init__(self, master, on_ok, defaults: dict | None = None):
        super().__init__(master)
        d = defaults or {}
        self.on_ok = on_ok
        self.title(t("bd.title"))
        self.geometry("520x720")
        self.resizable(False, False)
        self.transient(master)
        self.after(100, self.grab_set)
        self.grid_columnconfigure(1, weight=1)

        self.site = self._entry(0, t("bd.site_req"), d.get("site", ""), t("bd.site_ph"))
        self.url = self._entry(1, t("col.url"), d.get("url", ""), t("bd.url_ph"))
        self.vendor = self._entry(2, t("col.vendor"), d.get("vendor", ""), t("bd.vendor_ph"))
        self.type = ctk.CTkSegmentedButton(self, values=disp_list(TYPES))
        self.type.set(tv(d.get("type", TYPES[0])))
        self._row(3, t("col.type"), self.type)
        self.cat_choices = master.category_choices()
        self.category = ctk.CTkComboBox(self, values=disp_list(self.cat_choices))
        self.category.set(tv(d.get("category", "")))
        self._row(4, t("col.category"), self.category)
        self.genre_choices = master.genre_choices()
        self.genre = ctk.CTkComboBox(self, values=disp_list(self.genre_choices))
        self.genre.set(tv(d.get("genre", "")))
        self._row(5, t("col.genre"), self.genre)
        self.acq = ctk.CTkSegmentedButton(self, values=disp_list(ACQUISITIONS))
        self.acq.set(tv(d.get("acquisition", ACQUISITIONS[0])))
        self._row(6, t("col.acquisition"), self.acq)
        self.status = ctk.CTkSegmentedButton(self, values=disp_list(STATUSES))
        self.status.set(tv(d.get("status", STATUSES[0])))
        self._row(7, t("col.status"), self.status)

        head = ctk.CTkFrame(self, fg_color="transparent")
        head.grid(row=8, column=0, columnspan=2, padx=16, sticky="ew")
        ctk.CTkLabel(head, text=t("bd.names")).pack(side="left")
        ctk.CTkButton(head, text=t("bd.extract"), width=250,
                      command=self.paste_extract).pack(side="right")
        self.names = ctk.CTkTextbox(self, height=260)
        self.names.grid(row=9, column=0, columnspan=2, padx=16, pady=(4, 0), sticky="nsew")
        self.grid_rowconfigure(9, weight=1)
        self.hint = ctk.CTkLabel(self, text=t("bd.hint"),
                                 text_color="gray", wraplength=480, justify="left")
        self.hint.grid(row=10, column=0, columnspan=2, padx=16, pady=4, sticky="w")

        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=11, column=0, columnspan=2, pady=12)
        ctk.CTkButton(bar, text=t("btn.add"), width=100, command=self.submit).pack(side="left", padx=6)
        ctk.CTkButton(bar, text=t("btn.cancel"), width=100, fg_color="gray40",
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
            messagebox.showinfo(t("extract.title"), t("bd.no_clip"), parent=self)
            return
        found = extract_product_names(text)
        have = {ln.strip() for ln in self.names.get("1.0", "end").splitlines()}
        new = [n for n in found if n not in have]
        if new:
            cur = self.names.get("1.0", "end").rstrip("\n")
            self.names.insert("end", ("\n" if cur else "") + "\n".join(new))
        self.hint.configure(text=t("bd.extracted", n=len(new))
                            if new else t("bd.none_found"))

    def submit(self):
        site = self.site.get().strip()
        names = [ln.strip() for ln in self.names.get("1.0", "end").splitlines() if ln.strip()]
        if not site or not names:
            messagebox.showwarning(t("err.input"), t("bd.required"), parent=self)
            return
        url = self.url.get().strip()
        if url and not url.lower().startswith(("http://", "https://")):
            messagebox.showwarning(t("err.input"), t("err.url"), parent=self)
            return
        common = {"site": site, "url": url, "vendor": self.vendor.get().strip(),
                  "type": canon(self.type.get(), TYPES), "category": canon(self.category.get().strip(), self.cat_choices),
                  "genre": canon(self.genre.get().strip(), self.genre_choices),
                  "acquisition": canon(self.acq.get(), ACQUISITIONS),
                  "status": canon(self.status.get(), STATUSES),
                  "purchase_date": "", "memo": ""}
        if self.on_ok([{**common, "name": n} for n in names]):
            self.destroy()
