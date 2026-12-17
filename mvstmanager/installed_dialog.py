"""Dialog to pick and register unregistered plugins from those installed (standard VST3 folders)"""
from tkinter import messagebox, ttk

from .constants import ACQUISITIONS, TYPES
from .i18n import canon, disp_list, t, tv
from .scanner import list_vst3_plugins, norm_name, vst3_default_dirs
from .ui import Choice, Dialog

CHECK = "✓"


class InstalledDialog(Dialog):
    def __init__(self, app):
        super().__init__(app, t("ins.title"), "640x560", resizable=True)
        self.app = app
        self.checked: set[int] = set()
        dirs = vst3_default_dirs()
        self.plugins = self._unregistered(list_vst3_plugins(dirs)) if dirs else []

        ttk.Label(self, text=t("ins.intro"), wraplength=600, justify="left").pack(anchor="w", padx=12, pady=(10, 4))
        wrap = ttk.Frame(self)
        wrap.pack(fill="both", expand=True, padx=12, pady=4)
        self.tree = ttk.Treeview(wrap, columns=("on", "name", "vendor"), show="headings", selectmode="browse")
        self.tree.heading("on", text="")
        self.tree.heading("name", text=t("col.name"))
        self.tree.heading("vendor", text=t("ins.folder_col"))
        self.tree.column("on", width=36, anchor="center", stretch=False)
        self.tree.column("name", width=320)
        self.tree.column("vendor", width=180)
        sb = ttk.Scrollbar(wrap, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.tree.bind("<Button-1>", self._click)
        self.tree.bind("<space>", lambda e: self._toggle_selected())

        self.info = ttk.Label(self, style="Muted.TLabel")
        self.info.pack(anchor="w", padx=12)
        opts = ttk.Frame(self)
        opts.pack(fill="x", padx=12, pady=(6, 0))
        ttk.Label(opts, text=t("col.type") + ":").grid(row=0, column=0, sticky="e", padx=(0, 6), pady=2)
        self.type = Choice(opts, disp_list(TYPES))
        self.type.set(tv(TYPES[0]))
        self.type.grid(row=0, column=1, sticky="w")
        ttk.Label(opts, text=t("col.acquisition") + ":").grid(row=1, column=0, sticky="e", padx=(0, 6), pady=2)
        self.acq = Choice(opts, disp_list(ACQUISITIONS))
        self.acq.set(tv(ACQUISITIONS[0]))
        self.acq.grid(row=1, column=1, sticky="w")

        bar = ttk.Frame(self)
        bar.pack(fill="x", padx=12, pady=10)
        ttk.Button(bar, text=t("ins.select_all"), command=self.select_all).pack(side="left")
        ttk.Button(bar, text=t("flt.clear"), command=self.clear).pack(side="left", padx=6)
        ttk.Button(bar, text=t("btn.cancel"), command=self.destroy).pack(side="right")
        ttk.Button(bar, text=t("ins.apply"), command=self.apply).pack(side="right", padx=6)
        self.render()

    def _unregistered(self, plugins: list[dict]) -> list[dict]:
        """Exclude those already registered (same name; a vendor-name prefix is ignored)"""
        keys: set[str] = set()
        for i in self.app.store.items:
            n, v = norm_name(i["name"]), norm_name(i["vendor"])
            keys.add(n)
            if v and n.startswith(v):
                keys.add(n[len(v):])
        return [p for p in plugins if norm_name(p["name"]) not in keys]

    def render(self):
        self.tree.delete(*self.tree.get_children())
        for idx, p in enumerate(self.plugins):
            self.tree.insert("", "end", iid=str(idx),
                             values=(CHECK if idx in self.checked else "", p["name"], p["vendor"]))
        if not vst3_default_dirs():
            self.info.configure(text=t("ins.no_dir"))
        elif not self.plugins:
            self.info.configure(text=t("ins.none"))
        else:
            self.info.configure(text=t("ins.count", n=len(self.plugins), c=len(self.checked)))

    def _flip(self, idx: int):
        self.checked ^= {idx}
        self.render()
        self.tree.selection_set(str(idx))

    def _click(self, event):
        if self.tree.identify_region(event.x, event.y) == "cell":
            row = self.tree.identify_row(event.y)
            if row and self.tree.identify_column(event.x) == "#1":
                self._flip(int(row))
                return "break"

    def _toggle_selected(self):
        sel = self.tree.selection()
        if sel:
            self._flip(int(sel[0]))

    def select_all(self):
        self.checked = set(range(len(self.plugins)))
        self.render()

    def clear(self):
        self.checked = set()
        self.render()

    def apply(self):
        if not self.checked:
            return
        common = {"site": "", "bundle": "", "url": "", "category": "", "genre": "", "purchase_date": "",
                  "memo": "", "status": "Owned", "type": canon(self.type.get(), TYPES),
                  "acquisition": canon(self.acq.get(), ACQUISITIONS)}
        rows = [{**common, "name": self.plugins[i]["name"], "vendor": self.plugins[i]["vendor"]}
                for i in sorted(self.checked)]
        n = self.app.store.add_many(rows)
        self.app.commit()
        messagebox.showinfo(t("ins.title"), t("ins.done", n=n), parent=self)
        self.destroy()
