"""Dialog for adding many products at once, tied to one management site (one URL) or bundle"""
from tkinter import messagebox, ttk

from .constants import ACQUISITIONS, STATUSES, TYPES
from .i18n import canon, disp_list, t, tv
from .page_parser import extract_product_names
from .ui import Choice, Dialog, text_widget


class BulkAddDialog(Dialog):
    """Open the management site's account page and paste product names, one per line, to register them.
    Fields common to all (site, URL, vendor, bundle, type, ...) get the same value for every item."""

    def __init__(self, master, on_ok, defaults: dict | None = None, bundle_mode: bool = False):
        super().__init__(master, t("bd.title_bundle") if bundle_mode else t("bd.title"), "560x700", resizable=True)
        d = defaults or {}
        self.on_ok = on_ok
        self.bundle_mode = bundle_mode
        self.columnconfigure(1, weight=1)

        self.site = self._entry(0, t("bd.site_opt") if bundle_mode else t("bd.site_req"),
                                d.get("site", ""), t("bd.site_ph"))
        self.url = self._entry(1, t("col.url"), d.get("url", ""), t("bd.url_ph"))
        self.vendor = self._entry(2, t("col.vendor"), d.get("vendor", ""), t("bd.vendor_ph"))
        self.bundle = self._entry(3, t("bd.bundle_req") if bundle_mode else t("bd.bundle_opt"),
                                  d.get("bundle", ""), t("bd.bundle_ph") if bundle_mode else t("bd.bundle_ph_opt"))
        self.type = Choice(self, disp_list(TYPES))
        self.type.set(tv(d.get("type", TYPES[0])))
        self._row(4, t("col.type"), self.type)
        self.cat_choices = master.category_choices()
        self.category = ttk.Combobox(self, values=disp_list(self.cat_choices))
        self.category.set(tv(d.get("category", "")))
        self._row(5, t("col.category"), self.category)
        self.genre_choices = master.genre_choices()
        self.genre = ttk.Combobox(self, values=disp_list(self.genre_choices))
        self.genre.set(tv(d.get("genre", "")))
        self._row(6, t("col.genre"), self.genre)
        self.acq = Choice(self, disp_list(ACQUISITIONS))
        self.acq.set(tv(d.get("acquisition", ACQUISITIONS[0])))
        self._row(7, t("col.acquisition"), self.acq)
        self.status = Choice(self, disp_list(STATUSES))
        self.status.set(tv(d.get("status", STATUSES[0])))
        self._row(8, t("col.status"), self.status)

        head = ttk.Frame(self)
        head.grid(row=9, column=0, columnspan=2, padx=16, pady=(8, 0), sticky="ew")
        ttk.Label(head, text=t("bd.names_bundle") if bundle_mode else t("bd.names")).pack(side="left")
        ttk.Button(head, text=t("bd.extract"), command=self.paste_extract).pack(side="right")
        self.names = text_widget(self, height=8)
        self.names.grid(row=10, column=0, columnspan=2, padx=16, pady=(4, 0), sticky="nsew")
        self.rowconfigure(10, weight=1)
        self.hint = ttk.Label(self, text=t("bd.hint"), style="Muted.TLabel", wraplength=520, justify="left")
        self.hint.grid(row=11, column=0, columnspan=2, padx=16, pady=4, sticky="w")

        bar = ttk.Frame(self)
        bar.grid(row=12, column=0, columnspan=2, pady=12)
        ttk.Button(bar, text=t("btn.add"), command=self.submit).pack(side="left", padx=6)
        ttk.Button(bar, text=t("btn.cancel"), command=self.destroy).pack(side="left", padx=6)
        (self.bundle if bundle_mode else self.site).focus()

    def _row(self, r, label, widget):
        ttk.Label(self, text=label).grid(row=r, column=0, padx=(16, 8), pady=4, sticky="ne")
        widget.grid(row=r, column=1, padx=(0, 16), pady=4, sticky="ew")

    def _entry(self, r, label, value, hint):
        box = ttk.Frame(self)
        e = ttk.Entry(box)
        e.insert(0, value)
        e.pack(fill="x")
        ttk.Label(box, text=hint, style="Muted.TLabel").pack(anchor="w")
        self._row(r, label, box)
        return e

    def paste_extract(self):
        try:
            text = self.clipboard_get()
        except Exception:  # noqa: BLE001  (empty or non-text)
            messagebox.showinfo(t("extract.title"), t("bd.no_clip"), parent=self)
            return
        found = extract_product_names(text)
        have = {ln.strip() for ln in self.names.get("1.0", "end").splitlines()}
        new = [n for n in found if n not in have]
        if new:
            cur = self.names.get("1.0", "end").rstrip("\n")
            self.names.insert("end", ("\n" if cur else "") + "\n".join(new))
        self.hint.configure(text=t("bd.extracted", n=len(new)) if new else t("bd.none_found"))

    def submit(self):
        site = self.site.get().strip()
        bundle = self.bundle.get().strip()
        names = [ln.strip() for ln in self.names.get("1.0", "end").splitlines() if ln.strip()]
        if not names or not (bundle if self.bundle_mode else site):
            messagebox.showwarning(t("err.input"), t("bd.required_bundle" if self.bundle_mode else "bd.required"),
                                   parent=self)
            return
        url = self.url.get().strip()
        if url and not url.lower().startswith(("http://", "https://")):
            messagebox.showwarning(t("err.input"), t("err.url"), parent=self)
            return
        common = {"site": site, "bundle": bundle, "url": url, "vendor": self.vendor.get().strip(),
                  "type": canon(self.type.get(), TYPES),
                  "category": canon(self.category.get().strip(), self.cat_choices),
                  "genre": canon(self.genre.get().strip(), self.genre_choices),
                  "acquisition": canon(self.acq.get(), ACQUISITIONS),
                  "status": canon(self.status.get(), STATUSES),
                  "purchase_date": "", "memo": ""}
        if self.on_ok([{**common, "name": n} for n in names]):
            self.destroy()
