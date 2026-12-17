"""Management of user-registered values (category, genre, vendor, etc.): add, rename, delete"""
import tkinter as tk
from collections import Counter
from tkinter import messagebox, ttk

from .constants import DEFAULT_VALUES
from .i18n import get_lang, t
from .settings import save_settings
from .ui import Dialog

KEYS = ("category", "genre", "bundle", "vendor", "site")


def registered(settings: dict, key: str) -> list[str]:
    """Manually registered values, offered as suggestions even if no item uses them yet"""
    return list(settings.get("registered", {}).get(key, []))


def add_defaults(settings: dict, key: str) -> int:
    """Add the unregistered defaults (for the current display language) to the registered values and return how many were added"""
    reg = registered(settings, key)
    new = [v for v in DEFAULT_VALUES.get(key, {}).get(get_lang(), []) if v not in reg]
    if new:
        settings.setdefault("registered", {})[key] = reg + new
    return len(new)


def seed_defaults(settings: dict) -> bool:
    """Insert the default categories and genres on the first run only. Returns True if anything changed.
    They are not re-added after the user deletes them (to re-add, use "Add defaults" in the manager)."""
    if settings.get("defaults_seeded"):
        return False
    for key in DEFAULT_VALUES:
        add_defaults(settings, key)
    settings["defaults_seeded"] = True
    return True


def all_values(app, key: str) -> list[str]:
    """Manually registered values + values in use by items (shared by input suggestions and the manager list)"""
    used = {i[key] for i in app.store.items if i[key]}
    return sorted(set(registered(app.settings, key)) | used, key=str.lower)


class _Tab(ttk.Frame):
    def __init__(self, parent, app, key: str):
        super().__init__(parent)
        self.app, self.key = app, key
        self.names: list[str] = []
        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)

        left = ttk.LabelFrame(self, text=t("val.list"))
        left.grid(row=0, column=0, sticky="ns", padx=(8, 4), pady=8)
        self.tree = ttk.Treeview(left, columns=("name", "n"), show="headings", selectmode="browse", height=14)
        self.tree.heading("name", text=t("val.name"))
        self.tree.heading("n", text=t("val.count_col"))
        self.tree.column("name", width=200)
        self.tree.column("n", width=60, anchor="center", stretch=False)
        sb = ttk.Scrollbar(left, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.grid(row=0, column=0, sticky="ns", padx=(6, 0), pady=6)
        sb.grid(row=0, column=1, sticky="ns", pady=6)
        btns = ttk.Frame(left)
        btns.grid(row=1, column=0, columnspan=2, pady=(0, 6))
        ttk.Button(btns, text=t("btn.add"), command=self.add).pack(side="left", padx=4)
        ttk.Button(btns, text=t("btn.delete"), command=self.delete).pack(side="left", padx=4)
        if key in DEFAULT_VALUES:
            ttk.Button(btns, text=t("val.defaults"), command=self.add_defaults).pack(side="left", padx=4)

        right = ttk.LabelFrame(self, text=t("val.selected"))
        right.grid(row=0, column=1, sticky="nsew", padx=(4, 8), pady=8)
        right.columnconfigure(1, weight=1)
        ttk.Label(right, text=t("val.name") + ":").grid(row=0, column=0, padx=8, pady=(12, 6), sticky="e")
        self.name_var = tk.StringVar()
        self.entry = ttk.Entry(right, textvariable=self.name_var)
        self.entry.grid(row=0, column=1, padx=(0, 8), pady=(12, 6), sticky="ew")
        self.entry.bind("<Return>", lambda e: self.rename())
        self.entry.bind("<FocusOut>", lambda e: self.rename())
        self.used_lbl = ttk.Label(right, text="")
        self.used_lbl.grid(row=1, column=1, padx=(0, 8), pady=4, sticky="w")
        ttk.Label(right, text=t("val.hint"), style="Muted.TLabel", wraplength=300, justify="left").grid(
            row=2, column=0, columnspan=2, padx=8, pady=8, sticky="w")

        self.tree.bind("<<TreeviewSelect>>", lambda e: self.show_selected())
        self.render()

    def counts(self) -> Counter:
        return Counter(i[self.key] for i in self.app.store.items if i[self.key])

    def render(self, select: str | None = None):
        self.names = all_values(self.app, self.key)
        counts = self.counts()
        self.tree.delete(*self.tree.get_children())
        for idx, name in enumerate(self.names):
            self.tree.insert("", "end", iid=str(idx), values=(name, counts.get(name, 0)))
        if self.names:
            self.tree.selection_set(str(self.names.index(select)) if select in self.names else "0")
        self.show_selected()

    def current(self) -> str | None:
        sel = self.tree.selection()
        return self.names[int(sel[0])] if sel else None

    def show_selected(self):
        name = self.current()
        self.entry.configure(state="normal" if name is not None else "disabled")
        self.name_var.set(name or "")
        self.used_lbl.configure(text=t("val.used", n=self.counts().get(name, 0)) if name is not None else "")

    def _save_registered(self, names: list[str]):
        self.app.settings.setdefault("registered", {})[self.key] = names
        save_settings(self.app.settings)

    def add(self):
        base, n = t("val.new"), 1
        name = base
        while name in self.names:
            n += 1
            name = f"{base} {n}"
        self._save_registered(registered(self.app.settings, self.key) + [name])
        self.render(name)
        self.entry.focus()
        self.entry.selection_range(0, "end")

    def rename(self):
        old = self.current()
        new = self.name_var.get().strip()
        if old is None or not new or new == old:
            if old is not None:
                self.name_var.set(old)  # If emptied, fall back to the original name
            return
        reg = [new if n == old else n for n in registered(self.app.settings, self.key)]
        self._save_registered(list(dict.fromkeys(reg)))  # If it matches an existing value, the two are merged
        changed = False
        for i in self.app.store.items:
            if i[self.key] == old:
                i[self.key] = new
                changed = True
        if changed:
            self.app.commit()
        self.render(new)

    def add_defaults(self):
        n = add_defaults(self.app.settings, self.key)
        save_settings(self.app.settings)
        self.render()
        messagebox.showinfo(t("val.title"), t("val.defaults_done", n=n), parent=self)

    def delete(self):
        name = self.current()
        if name is None:
            return
        n = self.counts().get(name, 0)
        if n and not messagebox.askyesno(t("val.delete_title"), t("val.delete_used", n=n, name=name,
                                                                  field=t(f"col.{self.key}")), parent=self):
            return
        self._save_registered([r for r in registered(self.app.settings, self.key) if r != name])
        if n:
            for i in self.app.store.items:
                if i[self.key] == name:
                    i[self.key] = ""
            self.app.commit()
        self.render()


class ValuesDialog(Dialog):
    def __init__(self, app):
        super().__init__(app, t("val.title"), "700x470", resizable=True)
        ttk.Label(self, text=t("val.intro")).pack(anchor="w", padx=12, pady=(10, 0))
        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=4, pady=4)
        for key in KEYS:
            nb.add(_Tab(nb, app, key), text=t(f"col.{key}"))
        ttk.Button(self, text=t("set.close"), command=self.destroy).pack(pady=(0, 10))
