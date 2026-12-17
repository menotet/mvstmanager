"""Main window"""
import threading
import tkinter as tk
import webbrowser
from datetime import datetime
from tkinter import filedialog, messagebox, ttk

from .bulk_dialog import BulkAddDialog
from .constants import COLUMNS, STATUSES
from .edit_dialog import EditDialog
from .eula import ensure_eula_accepted
from .filter_popup import SECTIONS, FilterPopup
from .backup_dialog import BackupDialog
from . import updater
from .update_dialog import UpdateDialog
from .updater import run_async
from .version import DEFAULT_CHANNEL
from . import google_drive as gd
from .cloud_backup import backup_now, backup_ready
from .columns_popup import ColumnsPopup
from .inspector import Inspector
from .installed_dialog import InstalledDialog
from .i18n import detect_lang, set_lang, t, tv
from .menubar import build_menubar
from .scanner import install_state, scan_async, vst3_default_dirs
from .settings import load_settings, save_settings
from .settings_dialog import SettingsDialog
from .store import Store
from .values_dialog import all_values, seed_defaults
from .ui import apply_theme, palette


MIN_COL_WIDTH = 30  # Minimum column width (px)
FILL_COL = "_fill"  # Empty rightmost column that absorbs spare width


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.withdraw()  # Keep hidden during the first draw to avoid flicker
        self.settings = load_settings()
        set_lang(self.settings.get("lang") or detect_lang())
        if seed_defaults(self.settings):  # First run only: register the default categories and genres
            save_settings(self.settings)
        apply_theme(self, self.settings.get("theme", "system"))
        self.title("VST & Sample Manager")
        self.geometry("1100x640")
        self.minsize(820, 420)
        self.store = Store()
        self.sort_key, self.sort_rev = "name", False
        self.scan_blob: str | None = None  # None = not scanned yet
        self.scan_gen = 0
        # Per-field filters: empty set = no filtering
        self.filters: dict[str, set[str]] = {key: set() for key, _, _ in SECTIONS}
        self._filter_win = None
        self._columns_win = None
        self._dl_cache: dict[tuple[str, str], str] = {}  # (name, vendor) -> install state
        self._search_job = None
        self._backup_job = None
        # Visible columns (name is always shown) and the detail panel state; restored from settings
        saved_cols = self.settings.get("columns")
        self.col_vars = {k: tk.BooleanVar(value=saved_cols is None or k in saved_cols)
                         for k, _ in COLUMNS if k != "name"}
        self.inspector_var = tk.BooleanVar(value=self.settings.get("inspector", True))
        self.inspector: Inspector | None = None

        self._build_ui()
        self.deiconify()
        updater.cleanup_old_exe()
        self.after(100, self._eula_gate)

    def _build_ui(self):
        self.theme_var, self.lang_var = build_menubar(self)
        self._build_filters()
        self._build_table()
        self._build_footer()
        self.refresh()

    def rebuild_ui(self):
        """Rebuild the UI to apply a language or theme change"""
        for win in (self._filter_win, self._columns_win):
            if win is not None and win.winfo_exists():
                win.destroy()
        q = self.q.get()
        for w in self.winfo_children():
            if not isinstance(w, tk.Toplevel):
                w.destroy()
        self._build_ui()
        self.q.set(q)

    def set_language(self, lang: str):
        set_lang(lang)
        self.settings["lang"] = lang
        save_settings(self.settings)
        self.after(10, self.rebuild_ui)

    def _eula_gate(self):
        """Show the license agreement on first launch; quit if it is not accepted."""
        if ensure_eula_accepted(self):
            self.start_scan()
            self._startup_update_check()
        else:
            self.destroy()

    # ---------- UI ----------
    def _build_filters(self):
        bar = ttk.Frame(self)
        bar.pack(fill="x", padx=12, pady=(10, 4))
        ttk.Label(bar, text=t("search")).pack(side="left")
        self.q = tk.StringVar()
        self.q.trace_add("write", lambda *_: self._on_search())
        ttk.Entry(bar, textvariable=self.q, width=36).pack(side="left", padx=(6, 0))
        self.filter_btn = ttk.Button(bar, text=t("filter") + " ▾", command=self.open_filter)
        self.filter_btn.pack(side="left", padx=(8, 0))
        self.columns_btn = ttk.Button(bar, text=t("btn.columns") + " ▾", command=self.open_columns_from_button)
        self.columns_btn.pack(side="left", padx=(6, 0))
        ttk.Label(bar, text=t("search_hint"), style="Muted.TLabel").pack(side="left", padx=12)

    def _on_search(self):
        """Wait briefly and apply once, instead of redrawing on every keystroke"""
        if self._search_job:
            self.after_cancel(self._search_job)
        self._search_job = self.after(150, self.refresh)

    def open_filter(self):
        if self._filter_win is not None and self._filter_win.winfo_exists():
            self._filter_win.destroy()
            return
        self._filter_win = FilterPopup(self, self.filter_btn, self.refresh)

    def _update_filter_label(self):
        n = sum(len(s) for s in self.filters.values())
        self.filter_btn.configure(text=f"{t('filter')} ({n}) ▾" if n else f"{t('filter')} ▾")

    # ---------- Column visibility / detail panel ----------
    def open_columns(self, anchor=None):
        """Column chooser popup; calling it again closes it"""
        if self._columns_win is not None and self._columns_win.winfo_exists():
            self._columns_win.destroy()
            return
        self._columns_win = ColumnsPopup(self, anchor)

    def open_columns_from_button(self):
        self.open_columns(self.columns_btn)

    def visible_columns(self) -> list[str]:
        return [k for k, _ in COLUMNS if k == "name" or self.col_vars[k].get()]

    def apply_columns(self):
        self.tree.configure(displaycolumns=self.visible_columns() + [FILL_COL])
        self._schedule_separators()
        self.settings["columns"] = self.visible_columns()
        save_settings(self.settings)

    def toggle_inspector(self):
        self.settings["inspector"] = self.inspector_var.get()
        save_settings(self.settings)
        self.after(10, self.rebuild_ui)

    def update_inspector(self):
        if self.inspector is not None:
            self.inspector.show(self.selected())

    def _build_table(self):
        outer = ttk.PanedWindow(self, orient="horizontal")
        outer.pack(fill="both", expand=True, padx=12, pady=6)
        wrap = ttk.Frame(outer)
        outer.add(wrap, weight=1)
        self.inspector = None
        if self.inspector_var.get():
            self.inspector = Inspector(outer, self)
            outer.add(self.inspector, weight=0)
        self.tree = ttk.Treeview(wrap, columns=[c[0] for c in COLUMNS] + [FILL_COL], show="headings", selectmode="browse")
        for key, w in COLUMNS:
            self.tree.heading(key, text=t(f"col.{key}"), command=lambda k=key: self.sort_by(k))
            # Default width is w. The minimum width is small so columns can be dragged narrower; with many columns, scroll horizontally.
            # No column stretches (a stretching column would refill the spare space and undo narrowing)
            self.tree.column(key, width=w, minwidth=MIN_COL_WIDTH, stretch=False)
        # Spare width is absorbed by the empty rightmost column
        self.tree.heading(FILL_COL, text="")
        self.tree.column(FILL_COL, width=20, minwidth=0, stretch=True)
        vsb = ttk.Scrollbar(wrap, orient="vertical", command=self.tree.yview)
        hsb = ttk.Scrollbar(wrap, orient="horizontal", command=self.tree.xview)
        def on_xscroll(first, last):  # Move the column separators along with horizontal scrolling
            hsb.set(first, last)
            self._schedule_separators()
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=on_xscroll)
        self._sep_lines: list[tk.Frame] = []
        self._sep_job = None
        self.tree.bind("<Configure>", lambda e: self._schedule_separators(), add="+")
        self.tree.bind("<B1-Motion>", lambda e: self._schedule_separators(), add="+")  # While dragging a column width
        wrap.rowconfigure(0, weight=1)
        wrap.columnconfigure(0, weight=1)
        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        self.tree.bind("<Shift-MouseWheel>", lambda e: self.tree.xview_scroll(-1 * (e.delta // 120) * 3, "units"))
        self.tree.configure(displaycolumns=self.visible_columns() + [FILL_COL])
        self.tree.bind("<<TreeviewSelect>>", lambda e: self.update_inspector())
        self.tree.bind("<Double-1>", lambda e: self.edit_item())
        self.tree.bind("<Return>", lambda e: self.edit_item())
        self.tree.bind("<Delete>", lambda e: self.delete_item())
        self.bind("<Control-v>", self.on_paste)
        self.tree.tag_configure("wish", foreground=palette()["muted"])

    def _build_footer(self):
        bar = ttk.Frame(self)
        bar.pack(fill="x", padx=12, pady=(6, 12))
        for key, cmd in (("btn.add", self.add_item), ("btn.bulk_add", self.bulk_add),
                         ("btn.bundle_add", self.bundle_add), ("btn.edit", self.edit_item),
                         ("btn.open_url", self.open_url)):
            ttk.Button(bar, text=t(key), command=cmd).pack(side="left", padx=(0, 6))
        ttk.Button(bar, text=t("btn.delete"), style="Danger.TButton", command=self.delete_item).pack(side="left")
        ttk.Button(bar, text=t("btn.scan"), command=self.start_scan).pack(side="left", padx=(16, 0))
        ttk.Button(bar, text=t("btn.from_installed"), command=self.add_from_installed).pack(side="left", padx=(6, 0))
        self.count = ttk.Label(bar, text="")
        self.count.pack(side="right")
        self.scan_label = ttk.Label(bar, text="", style="Muted.TLabel")
        self.scan_label.pack(side="right", padx=16)

    # ---------- settings / theme ----------
    def set_theme(self, mode):
        """mode: system / light / dark"""
        self.settings["theme"] = mode
        save_settings(self.settings)
        apply_theme(self, mode)
        self.after(10, self.rebuild_ui)  # Delay slightly so the menu does not destroy itself while running

    def open_settings(self):
        SettingsDialog(self)

    # ---------- Installed detection ----------
    def add_from_installed(self):
        InstalledDialog(self)

    def scan_paths(self) -> list[str]:
        """Scan targets: the standard VST3 folders (can be disabled in settings) + folders the user added"""
        paths = vst3_default_dirs() if self.settings.get("scan_vst3", True) else []
        for p in self.settings.get("scan_paths", []):
            if p and p not in paths:
                paths.append(p)
        return paths

    def start_scan(self):
        paths = self.scan_paths()
        self.scan_gen += 1
        gen = self.scan_gen
        if not paths:
            self.scan_blob = None
            self._dl_cache.clear()
            self.scan_label.configure(text="")
            self.refresh()
            return
        self.scan_label.configure(text=t("scanning"))
        scan_async(self, paths, lambda blob: self._on_scanned(gen, blob, len(paths)))

    def _on_scanned(self, gen, blob, n_paths):
        if gen != self.scan_gen:
            return  # A newer scan has started
        self.scan_blob = blob
        self._dl_cache.clear()
        self.scan_label.configure(text=t("scanned", n=n_paths))
        self.refresh()

    def cell(self, item: dict, key: str) -> str:
        if key == "dl":
            k = (item["name"], item["vendor"])
            if k not in self._dl_cache:
                self._dl_cache[k] = install_state(self.scan_blob, *k)
            return self._dl_cache[k]
        return item[key]

    # ---------- List ----------
    def visible(self):
        q = self.q.get().strip().lower()
        active = {k: v for k, v in self.filters.items() if v and not (k == "dl" and self.scan_blob is None)}
        out = []
        for i in self.store.items:
            if any(self.cell(i, k) not in vals for k, vals in active.items()):
                continue
            if q and q not in " ".join((i["name"], i["vendor"], i["site"], i["bundle"], i["category"], i["genre"], i["memo"], i["type"])).lower():
                continue
            out.append(i)
        out.sort(key=lambda i: self.cell(i, self.sort_key).lower(), reverse=self.sort_rev)
        return out

    def refresh(self):
        prev = self.tree.selection()
        self.tree.delete(*self.tree.get_children())
        rows = self.visible()
        for i in rows:
            vals = [tv(self.cell(i, k)).replace("\n", " ") for k, _ in COLUMNS] + [""]
            self.tree.insert("", "end", iid=i["id"], values=vals,
                             tags=("wish",) if i["status"] == STATUSES[1] else ())
        for key, _ in COLUMNS:
            mark = (" ▼" if self.sort_rev else " ▲") if key == self.sort_key else ""
            self.tree.heading(key, text=t(f"col.{key}") + mark)
        if prev and self.tree.exists(prev[0]):
            self.tree.selection_set(prev[0])  # Keep the selection across redraws
        self.update_inspector()
        self.count.configure(text=t("count", n=len(rows), total=len(self.store.items)))
        self._update_filter_label()
        self._schedule_separators()

    # ---------- Column separator lines ----------
    def _schedule_separators(self):
        if self._sep_job is None:
            self._sep_job = self.after_idle(self._draw_separators)

    def _draw_separators(self):
        """A ttk Treeview cannot draw vertical column lines, so overlay a thin line at each column's right edge.
        Do not overlay the heading (heading borders are used for dragging column widths)."""
        self._sep_job = None
        if not self.tree.winfo_exists():
            return
        rows = self.tree.get_children()
        top = self.tree.bbox(rows[0])[1] if rows and self.tree.bbox(rows[0]) else 28
        cols = [c for c in self.tree["displaycolumns"] if c != FILL_COL]
        widths = [int(self.tree.column(c, "width")) for c in self.tree["displaycolumns"]]
        total = sum(widths) or 1
        offset = round(self.tree.xview()[0] * total)
        view_w = self.tree.winfo_width()
        color = palette()["border"]
        xs, x = [], 0
        for c, w in zip(self.tree["displaycolumns"], widths):
            x += w
            if c != FILL_COL and 0 < x - offset < view_w:
                xs.append(x - offset - 1)
        while len(self._sep_lines) < len(xs):
            self._sep_lines.append(tk.Frame(self.tree, width=1, bd=0, highlightthickness=0))
        for i, line in enumerate(self._sep_lines):
            if i < len(xs):
                line.configure(bg=color)
                line.place(x=xs[i], y=top, width=1, relheight=1.0, height=-top)
                line.lift()
            else:
                line.place_forget()

    def sort_by(self, key):
        self.sort_rev = not self.sort_rev if key == self.sort_key else False
        self.sort_key = key
        self.refresh()

    def selected(self):
        sel = self.tree.selection()
        return next((i for i in self.store.items if i["id"] == sel[0]), None) if sel else None

    # ---------- Item actions ----------
    def _add_done(self, d):
        self.store.add(d)
        self.commit()

    def add_item(self):
        EditDialog(self, None, self._add_done)

    def _choices(self, key: str) -> list[str]:
        """Suggestions for input fields: manually registered values + values entered so far (no built-in suggestions)"""
        return all_values(self, key)

    def genre_choices(self) -> list[str]:
        return self._choices("genre")

    def bundle_choices(self) -> list[str]:
        return all_values(self, "bundle")

    def category_choices(self) -> list[str]:
        return self._choices("category")

    def _bulk_dialog(self, bundle_mode: bool):
        # If an item is selected, use its site, vendor, etc. as defaults
        sel = self.selected()
        keys = ("site", "url", "vendor", "type", "category", "genre", "acquisition", "status")
        defaults = {k: sel[k] for k in keys} if sel else None
        if defaults and not bundle_mode:
            defaults["bundle"] = sel["bundle"]

        def ok(rows) -> bool:
            n = self.store.add_many(rows)
            self.commit()
            messagebox.showinfo(t("bd.title_bundle" if bundle_mode else "bulk.title"),
                                t("bulk.done", n=n, dup=len(rows) - n))
            return True
        BulkAddDialog(self, ok, defaults, bundle_mode=bundle_mode)

    def bulk_add(self):
        self._bulk_dialog(False)

    def bundle_add(self):
        self._bulk_dialog(True)

    def on_paste(self, _event=None):
        """When a URL is pasted on the list screen, fetch it and open the confirm/edit dialog"""
        if isinstance(self.focus_get(), (tk.Entry, tk.Text)):
            return  # Do not interfere with normal pasting into the search box etc.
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
        else:
            self.schedule_backup()
        self.refresh()

    # ---------- Update ----------
    def open_update(self, auto_check: bool = False):
        UpdateDialog(self, auto_check)

    def _startup_update_check(self):
        """Startup check (only when enabled). Show the dialog only if a newer version exists; ignore failures silently."""
        if not self.settings.get("update_auto", True):
            return
        ch = self.settings.get("update_channel", DEFAULT_CHANNEL)

        def done(res, err):
            if res and res[1] and self.winfo_exists():
                self.open_update(auto_check=True)
        run_async(lambda: updater.check(ch), done, self)

    # ---------- Cloud backup ----------
    def open_backup(self):
        BackupDialog(self)

    def schedule_backup(self):
        """If auto backup is enabled, run it once, 2 seconds after the last of a series of saves"""
        if not self.settings.get("backup_enabled") or not backup_ready(self.settings):
            return
        if self._backup_job:
            self.after_cancel(self._backup_job)
        self._backup_job = self.after(2000, lambda: self.run_backup(manual=False))

    def run_backup(self, manual: bool, on_done=None):
        self._backup_job = None
        if not backup_ready(self.settings):
            if manual:
                messagebox.showinfo(t("bk.title"), t("bk.not_ready"))
            return

        def work():
            try:
                backup_now(self.settings)
                err = None
            except (OSError, gd.GoogleError) as e:
                err = e
            try:
                self.after(0, lambda: self._backup_finished(err, manual, on_done))
            except (tk.TclError, RuntimeError):
                pass  # Already closed
        threading.Thread(target=work, daemon=True).start()

    def _backup_finished(self, err, manual, on_done):
        if err:
            self.scan_label.configure(text=t("bk.fail", err=err))
            if manual:
                messagebox.showerror(t("bk.title"), t("bk.fail", err=err))
        else:
            when = f"{datetime.now():%Y-%m-%d %H:%M}"
            self.settings["last_backup"] = when
            save_settings(self.settings)
            self.scan_label.configure(text=t("bk.done", when=when))
            if manual:
                messagebox.showinfo(t("bk.title"), t("bk.done", when=when))
        if on_done:
            on_done(err is None, err)

    def restore_backup(self, read, parent=None) -> bool:
        """read: function returning the list of items (for one backup)"""
        try:
            raw = read()
        except (OSError, ValueError, KeyError, gd.GoogleError) as e:
            messagebox.showerror(t("err.generic"), str(e), parent=parent)
            return False
        if not messagebox.askyesno(t("bk.title"), t("bk.restore_confirm", n=len(raw)), parent=parent):
            return False
        self.store.replace_items(raw)
        self.commit()
        messagebox.showinfo(t("bk.title"), t("bk.restored", n=len(self.store.items)), parent=parent)
        return True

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
