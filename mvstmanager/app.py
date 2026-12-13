"""メインウィンドウ"""
import tkinter as tk
import webbrowser
from tkinter import filedialog, messagebox, ttk

import customtkinter as ctk

from .bulk_dialog import BulkAddDialog
from .constants import (CATEGORY_PRESETS, CATEGORY_PRESETS_EN, COLUMNS, GENRE_PRESETS, GENRE_PRESETS_EN,
                        STATUSES)
from .edit_dialog import EditDialog
from .eula import ensure_eula_accepted
from .filter_popup import SECTIONS, FilterPopup
from .i18n import detect_lang, get_lang, set_lang, t, tv
from .menubar import build_menubar
from .scanner import install_state, scan_async
from .settings import load_settings, save_settings
from .settings_dialog import SettingsDialog
from .store import Store


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.settings = load_settings()
        set_lang(self.settings.get("lang") or detect_lang())
        ctk.set_appearance_mode(self.settings.get("theme", "system"))
        ctk.set_default_color_theme("blue")
        self.title("VST & Sample Manager")
        self.geometry("1100x640")
        self.minsize(820, 420)
        self.store = Store()
        self.sort_key, self.sort_rev = "name", False
        self.scan_blob: str | None = None  # None = 未スキャン
        self.scan_gen = 0
        # 項目ごとのフィルタ: 空集合 = 絞り込みなし
        self.filters: dict[str, set[str]] = {key: set() for key, _, _ in SECTIONS}
        self._filter_win = None

        self._build_ui()
        self.after(100, self._eula_gate)

    def _build_ui(self):
        self.theme_var, self.lang_var = build_menubar(self)
        self._build_filters()
        self._build_table()
        self._build_footer()
        self.refresh()

    def set_language(self, lang: str):
        """表示言語を切り替え、画面を作り直す"""
        set_lang(lang)
        self.settings["lang"] = lang
        save_settings(self.settings)
        if self._filter_win is not None and self._filter_win.winfo_exists():
            self._filter_win.destroy()
        q = self.q.get()
        for w in self.winfo_children():
            if not isinstance(w, ctk.CTkToplevel):
                w.destroy()
        self._build_ui()
        self.q.set(q)

    def _eula_gate(self):
        """初回起動時は使用許諾を表示。同意しなければ終了。"""
        if ensure_eula_accepted(self):
            self.start_scan()
        else:
            self.destroy()

    # ---------- UI ----------
    def _build_filters(self):
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.pack(fill="x", padx=12, pady=(10, 4))
        self.q = ctk.StringVar()
        self.q.trace_add("write", lambda *_: self.refresh())
        ctk.CTkEntry(bar, textvariable=self.q, width=260,
                     placeholder_text=t("search_ph")).pack(side="left")
        self.filter_btn = ctk.CTkButton(bar, text=t("filter") + " ▾", width=100, command=self.open_filter)
        self.filter_btn.pack(side="left", padx=(8, 0))

    def open_filter(self):
        if self._filter_win is not None and self._filter_win.winfo_exists():
            self._filter_win.destroy()
            return
        self._filter_win = FilterPopup(self, self.filter_btn, self.refresh)

    def _update_filter_label(self):
        n = sum(len(s) for s in self.filters.values())
        self.filter_btn.configure(text=f"{t('filter')} ({n}) ▾" if n else f"{t('filter')} ▾")

    def _build_table(self):
        wrap = ctk.CTkFrame(self, corner_radius=8)
        wrap.pack(fill="both", expand=True, padx=16, pady=6)
        self.style = ttk.Style()
        self.style.theme_use("clam")
        self.tree = ttk.Treeview(wrap, columns=[c[0] for c in COLUMNS], show="headings", selectmode="browse")
        for key, w in COLUMNS:
            self.tree.heading(key, text=t(f"col.{key}"), command=lambda k=key: self.sort_by(k))
            self.tree.column(key, width=w, minwidth=50)
        sb = ctk.CTkScrollbar(wrap, command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True, padx=(6, 0), pady=6)
        sb.pack(side="right", fill="y", padx=4, pady=6)
        self.tree.bind("<Double-1>", lambda e: self.edit_item())
        self.tree.bind("<Return>", lambda e: self.edit_item())
        self.tree.bind("<Delete>", lambda e: self.delete_item())
        self.bind("<Control-v>", self.on_paste)
        self.apply_tree_theme()

    def _build_footer(self):
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.pack(fill="x", padx=16, pady=(6, 14))
        ctk.CTkButton(bar, text=t("btn.add"), width=80, command=self.add_item).pack(side="left")
        ctk.CTkButton(bar, text=t("btn.bulk_add"), width=100, command=self.bulk_add).pack(side="left", padx=(8, 0))
        ctk.CTkButton(bar, text=t("btn.edit"), width=80, command=self.edit_item).pack(side="left", padx=8)
        ctk.CTkButton(bar, text=t("btn.open_url"), width=110, command=self.open_url).pack(side="left")
        ctk.CTkButton(bar, text=t("btn.delete"), width=80, fg_color="#c0392b", hover_color="#962d22",
                      command=self.delete_item).pack(side="left", padx=8)
        self.count = ctk.CTkLabel(bar, text="")
        self.count.pack(side="right")
        self.scan_label = ctk.CTkLabel(bar, text="", text_color="gray")
        self.scan_label.pack(side="right", padx=16)

    # ---------- settings / theme ----------
    def set_theme(self, mode):
        """mode: system / light / dark"""
        ctk.set_appearance_mode(mode)
        self.settings["theme"] = mode
        self.theme_var.set(mode)
        save_settings(self.settings)
        self.after(50, self.apply_tree_theme)

    def open_settings(self):
        SettingsDialog(self)

    def apply_tree_theme(self):
        dark = ctk.get_appearance_mode() == "Dark"
        bg, fg, sel, head = ("#2b2b2b", "#e6e6e6", "#1f6aa5", "#3a3a3a") if dark else \
                            ("#ffffff", "#1a1a1a", "#3b8ed0", "#e5e5e5")
        s = self.style
        s.configure("Treeview", background=bg, fieldbackground=bg, foreground=fg,
                    rowheight=30, borderwidth=0, font=("Yu Gothic UI", 10))
        s.map("Treeview", background=[("selected", sel)], foreground=[("selected", "#ffffff")])
        s.configure("Treeview.Heading", background=head, foreground=fg, relief="flat",
                    font=("Yu Gothic UI", 10, "bold"))
        s.map("Treeview.Heading", background=[("active", head)])
        self.tree.tag_configure("wish", foreground="#8a8a8a" if dark else "#777777")

    # ---------- 導入済み判定 ----------
    def start_scan(self):
        paths = [p for p in self.settings.get("scan_paths", []) if p]
        self.scan_gen += 1
        gen = self.scan_gen
        if not paths:
            self.scan_blob = None
            self.scan_label.configure(text="")
            self.refresh()
            return
        self.scan_label.configure(text=t("scanning"))
        scan_async(self, paths, lambda blob: self._on_scanned(gen, blob, len(paths)))

    def _on_scanned(self, gen, blob, n_paths):
        if gen != self.scan_gen:
            return  # 新しいスキャンが始まっている
        self.scan_blob = blob
        self.scan_label.configure(text=t("scanned", n=n_paths))
        self.refresh()

    def cell(self, item: dict, key: str) -> str:
        if key == "dl":
            return install_state(self.scan_blob, item["name"], item["vendor"])
        return item[key]

    # ---------- 一覧 ----------
    def visible(self):
        q = self.q.get().strip().lower()
        active = {k: v for k, v in self.filters.items() if v and not (k == "dl" and self.scan_blob is None)}
        out = []
        for i in self.store.items:
            if any(self.cell(i, k) not in vals for k, vals in active.items()):
                continue
            if q and q not in " ".join((i["name"], i["vendor"], i["site"], i["category"], i["genre"], i["memo"], i["type"])).lower():
                continue
            out.append(i)
        out.sort(key=lambda i: self.cell(i, self.sort_key).lower(), reverse=self.sort_rev)
        return out

    def refresh(self):
        self.tree.delete(*self.tree.get_children())
        rows = self.visible()
        for i in rows:
            vals = [tv(self.cell(i, k)).replace("\n", " ") for k, _ in COLUMNS]
            self.tree.insert("", "end", iid=i["id"], values=vals,
                             tags=("wish",) if i["status"] == STATUSES[1] else ())
        for key, _ in COLUMNS:
            mark = (" ▼" if self.sort_rev else " ▲") if key == self.sort_key else ""
            self.tree.heading(key, text=t(f"col.{key}") + mark)
        self.count.configure(text=t("count", n=len(rows), total=len(self.store.items)))
        self._update_filter_label()

    def sort_by(self, key):
        self.sort_rev = not self.sort_rev if key == self.sort_key else False
        self.sort_key = key
        self.refresh()

    def selected(self):
        sel = self.tree.selection()
        return next((i for i in self.store.items if i["id"] == sel[0]), None) if sel else None

    # ---------- 項目操作 ----------
    def _add_done(self, d):
        self.store.add(d)
        self.commit()

    def add_item(self):
        EditDialog(self, None, self._add_done)

    def genre_choices(self) -> list[str]:
        used = {i["genre"] for i in self.store.items if i["genre"]}
        base = GENRE_PRESETS if get_lang() == "ja" else GENRE_PRESETS_EN
        return base + sorted(used - set(GENRE_PRESETS) - set(GENRE_PRESETS_EN) - set(base), key=str.lower)

    def category_choices(self) -> list[str]:
        """入力欄の候補: 既定 + 登録済みカテゴリ"""
        used = {i["category"] for i in self.store.items if i["category"]}
        base = CATEGORY_PRESETS if get_lang() == "ja" else CATEGORY_PRESETS_EN
        return base + sorted(used - set(CATEGORY_PRESETS) - set(CATEGORY_PRESETS_EN), key=str.lower)

    def bulk_add(self):
        # 選択中の項目があれば、そのサイト情報を初期値にする
        sel = self.selected()
        defaults = {k: sel[k] for k in ("site", "url", "vendor", "type", "category", "genre", "acquisition", "status")} if sel else None

        def ok(rows) -> bool:
            n = self.store.add_many(rows)
            self.commit()
            messagebox.showinfo(t("bulk.title"), t("bulk.done", n=n, dup=len(rows) - n))
            return True
        BulkAddDialog(self, ok, defaults)

    def on_paste(self, _event=None):
        """一覧画面でURLを貼り付けたら、取得して確認・編集ダイアログを開く"""
        if isinstance(self.focus_get(), (tk.Entry, tk.Text)):
            return  # 検索欄などへの通常の貼り付けを妨げない
        try:
            text = self.clipboard_get().strip()
        except tk.TclError:
            return
        url = text.splitlines()[0].strip() if text else ""
        if not url.lower().startswith(("http://", "https://")):
            return
        EditDialog(self, {"url": url}, self._add_done, autofetch=True)

    def edit_item(self):
        item = self.selected()
        if not item:
            return

        def ok(d):
            item.update(d)
            self.commit()
        EditDialog(self, item, ok)

    def delete_item(self):
        item = self.selected()
        if item and messagebox.askyesno(t("delete.title"), t("delete.msg", name=item["name"])):
            self.store.items.remove(item)
            self.commit()

    def open_url(self):
        item = self.selected()
        if not item:
            return
        if item["url"]:
            webbrowser.open(item["url"])
        else:
            messagebox.showinfo(t("nourl.title"), t("nourl.msg"))

    def commit(self):
        try:
            self.store.save()
        except OSError as e:
            messagebox.showerror(t("err.save"), str(e))
        self.refresh()

    # ---------- import / export ----------
    def do_import(self):
        p = filedialog.askopenfilename(filetypes=[("JSON/CSV", "*.json *.csv")])
        if not p:
            return
        try:
            n = self.store.import_file(p)
        except Exception as e:  # noqa: BLE001
            messagebox.showerror(t("err.generic"), str(e))
            return
        self.commit()
        messagebox.showinfo(t("import.title"), t("import.done", n=n))

    def do_export(self, csv_mode):
        ext = ".csv" if csv_mode else ".json"
        p = filedialog.asksaveasfilename(defaultextension=ext, initialfile="audiocatalog",
                                         filetypes=[(ext[1:].upper(), "*" + ext)])
        if not p:
            return
        try:
            (self.store.export_csv if csv_mode else self.store.export_json)(p)
        except OSError as e:
            messagebox.showerror(t("err.generic"), str(e))
