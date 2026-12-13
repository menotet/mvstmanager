"""VST & サンプル管理アプリ (仮実装) - customtkinter + JSON"""
import csv
import json
import shutil
import uuid
import webbrowser
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
import tkinter as tk

import customtkinter as ctk

DATA_DIR = Path.home() / "Documents" / "AudioCatalog"
DATA_FILE = DATA_DIR / "items.json"
BACKUP_DIR = DATA_DIR / "backups"
MAX_BACKUPS = 10

TYPES = ["VST", "Sample"]
STATUSES = ["所有済み", "ウィッシュリスト"]
FIELDS = ["name", "vendor", "type", "status", "purchase_date", "url", "memo"]
COLUMNS = [  # key, 見出し, 幅
    ("name", "名前", 220),
    ("vendor", "メーカー", 140),
    ("type", "種別", 70),
    ("status", "状態", 110),
    ("purchase_date", "購入日", 90),
    ("url", "URL", 220),
    ("memo", "メモ", 220),
]


SETTINGS_FILE = DATA_DIR / "settings.json"


def load_settings() -> dict:
    try:
        return json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def save_settings(d: dict):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    SETTINGS_FILE.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")


class Store:
    def __init__(self):
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        self.items: list[dict] = []
        self.load()
        self.daily_backup()

    def load(self):
        if not DATA_FILE.exists():
            return
        try:
            data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            bak = DATA_FILE.with_suffix(".json.bak")
            if bak.exists():
                messagebox.showwarning("読込エラー", "items.json を読めないため .bak から復元します。")
                data = json.loads(bak.read_text(encoding="utf-8"))
            else:
                messagebox.showerror("読込エラー", "items.json を読み込めません。")
                return
        raw = data["items"] if isinstance(data, dict) else data
        self.items = [self.normalize(i) for i in raw]

    @staticmethod
    def normalize(i: dict) -> dict:
        d = {k: str(i.get(k, "") or "") for k in FIELDS}
        d["id"] = i.get("id") or uuid.uuid4().hex
        if d["type"] not in TYPES:
            d["type"] = "VST"
        if d["status"] not in STATUSES:
            d["status"] = STATUSES[0]
        return d

    def save(self):
        payload = json.dumps({"version": 1, "items": self.items}, ensure_ascii=False, indent=2)
        tmp = DATA_FILE.with_suffix(".json.tmp")
        tmp.write_text(payload, encoding="utf-8")
        if DATA_FILE.exists():
            shutil.copy2(DATA_FILE, DATA_FILE.with_suffix(".json.bak"))
        tmp.replace(DATA_FILE)

    def daily_backup(self):
        if not DATA_FILE.exists():
            return
        BACKUP_DIR.mkdir(exist_ok=True)
        dest = BACKUP_DIR / f"items_{datetime.now():%Y%m%d}.json"
        if not dest.exists():
            shutil.copy2(DATA_FILE, dest)
        for old in sorted(BACKUP_DIR.glob("items_*.json"))[:-MAX_BACKUPS]:
            old.unlink(missing_ok=True)

    def export_json(self, path):
        Path(path).write_text(
            json.dumps({"version": 1, "items": self.items}, ensure_ascii=False, indent=2), encoding="utf-8")

    def export_csv(self, path):
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
            w.writeheader()
            w.writerows(self.items)

    def import_file(self, path) -> int:
        p = Path(path)
        if p.suffix.lower() == ".csv":
            with open(p, newline="", encoding="utf-8-sig") as f:
                raw = list(csv.DictReader(f))
        else:
            data = json.loads(p.read_text(encoding="utf-8"))
            raw = data["items"] if isinstance(data, dict) else data
        existing = {(i["name"].lower(), i["vendor"].lower()) for i in self.items}
        added = 0
        for r in raw:
            it = self.normalize(r)
            it["id"] = uuid.uuid4().hex
            if not it["name"] or (it["name"].lower(), it["vendor"].lower()) in existing:
                continue
            self.items.append(it)
            existing.add((it["name"].lower(), it["vendor"].lower()))
            added += 1
        return added


class EditDialog(ctk.CTkToplevel):
    def __init__(self, master, item: dict | None, on_ok):
        super().__init__(master)
        self.title("項目を編集" if item else "項目を追加")
        self.geometry("460x520")
        self.resizable(False, False)
        self.on_ok = on_ok
        self.item = item or {}
        self.transient(master)
        self.after(100, self.grab_set)

        self.grid_columnconfigure(1, weight=1)
        self.name = self._entry(0, "名前 *", "name")
        self.vendor = self._entry(1, "メーカー", "vendor")
        self.type = ctk.CTkSegmentedButton(self, values=TYPES)
        self.type.set(self.item.get("type", "VST"))
        self._row(2, "種別", self.type)
        self.status = ctk.CTkSegmentedButton(self, values=STATUSES)
        self.status.set(self.item.get("status", STATUSES[0]))
        self._row(3, "状態", self.status)
        self.date = self._entry(4, "購入日", "purchase_date", placeholder="YYYY-MM-DD")
        self.url = self._entry(5, "URL", "url", placeholder="https://...")
        self.memo = ctk.CTkTextbox(self, height=130)
        self.memo.insert("1.0", self.item.get("memo", ""))
        self._row(6, "メモ", self.memo)

        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=7, column=0, columnspan=2, pady=16)
        ctk.CTkButton(bar, text="保存", width=100, command=self.submit).pack(side="left", padx=6)
        ctk.CTkButton(bar, text="キャンセル", width=100, fg_color="gray40",
                      hover_color="gray30", command=self.destroy).pack(side="left", padx=6)
        self.name.focus()

    def _row(self, r, label, widget):
        ctk.CTkLabel(self, text=label).grid(row=r, column=0, padx=(16, 8), pady=8, sticky="ne")
        widget.grid(row=r, column=1, padx=(0, 16), pady=8, sticky="ew")

    def _entry(self, r, label, key, placeholder=""):
        e = ctk.CTkEntry(self, placeholder_text=placeholder)
        e.insert(0, self.item.get(key, ""))
        self._row(r, label, e)
        return e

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
            "name": name, "vendor": self.vendor.get().strip(), "type": self.type.get(),
            "status": self.status.get(), "purchase_date": date, "url": url,
            "memo": self.memo.get("1.0", "end").strip(),
        })
        self.destroy()


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.settings = load_settings()
        ctk.set_appearance_mode(self.settings.get("theme", "system"))
        ctk.set_default_color_theme("blue")
        self.title("VST & Sample Manager")
        self.geometry("1100x640")
        self.minsize(820, 420)
        self.store = Store()
        self.sort_key, self.sort_rev = "name", False

        self._build_toolbar()
        self._build_table()
        self._build_footer()
        self.refresh()

    # ---------- UI ----------
    def _build_toolbar(self):
        # --- 上段: ツールバー (インポート/エクスポート/設定を収容) ---
        tb = ctk.CTkFrame(self, corner_radius=0, height=48)
        tb.pack(fill="x")
        ctk.CTkLabel(tb, text="VST & Sample Manager",
                     font=ctk.CTkFont(size=16, weight="bold")).pack(side="left", padx=16, pady=10)
        ctk.CTkButton(tb, text="⚙ 設定", width=80, fg_color="transparent", border_width=1,
                      text_color=("gray10", "gray90"), command=self.open_settings).pack(side="right", padx=(4, 16))
        self.export_btn = ctk.CTkButton(tb, text="⬆ エクスポート ▾", width=130, fg_color="transparent",
                                        border_width=1, text_color=("gray10", "gray90"),
                                        command=self.show_export_menu)
        self.export_btn.pack(side="right", padx=4)
        ctk.CTkButton(tb, text="⬇ インポート", width=110, fg_color="transparent", border_width=1,
                      text_color=("gray10", "gray90"), command=self.do_import).pack(side="right", padx=4)

        # --- 下段: 検索・フィルタ ---
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.pack(fill="x", padx=16, pady=(12, 6))
        self.q = ctk.StringVar()
        self.q.trace_add("write", lambda *_: self.refresh())
        ctk.CTkEntry(bar, textvariable=self.q, width=260,
                     placeholder_text="🔍 名前・メーカー・メモで検索").pack(side="left")
        self.f_type = ctk.CTkSegmentedButton(bar, values=["すべて"] + TYPES, command=lambda _: self.refresh())
        self.f_type.set("すべて")
        self.f_type.pack(side="left", padx=(12, 0))
        self.f_status = ctk.CTkSegmentedButton(bar, values=["すべて"] + STATUSES, command=lambda _: self.refresh())
        self.f_status.set("すべて")
        self.f_status.pack(side="left", padx=(12, 0))

    def _build_table(self):
        wrap = ctk.CTkFrame(self, corner_radius=8)
        wrap.pack(fill="both", expand=True, padx=16, pady=6)
        self.style = ttk.Style()
        self.style.theme_use("clam")
        self.tree = ttk.Treeview(wrap, columns=[c[0] for c in COLUMNS], show="headings", selectmode="browse")
        for key, label, w in COLUMNS:
            self.tree.heading(key, text=label, command=lambda k=key: self.sort_by(k))
            self.tree.column(key, width=w, minwidth=50)
        sb = ctk.CTkScrollbar(wrap, command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True, padx=(6, 0), pady=6)
        sb.pack(side="right", fill="y", padx=4, pady=6)
        self.tree.bind("<Double-1>", lambda e: self.edit_item())
        self.tree.bind("<Return>", lambda e: self.edit_item())
        self.tree.bind("<Delete>", lambda e: self.delete_item())
        self.apply_tree_theme()

    def _build_footer(self):
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.pack(fill="x", padx=16, pady=(6, 14))
        ctk.CTkButton(bar, text="＋ 追加", width=90, command=self.add_item).pack(side="left")
        ctk.CTkButton(bar, text="編集", width=80, command=self.edit_item).pack(side="left", padx=8)
        ctk.CTkButton(bar, text="🌐 URLを開く", width=110, command=self.open_url).pack(side="left")
        ctk.CTkButton(bar, text="削除", width=80, fg_color="#c0392b", hover_color="#962d22",
                      command=self.delete_item).pack(side="left", padx=8)
        self.count = ctk.CTkLabel(bar, text="")
        self.count.pack(side="right")

    # ---------- settings / theme ----------
    def set_theme(self, mode):
        """mode: system / light / dark"""
        ctk.set_appearance_mode(mode)
        self.settings["theme"] = mode
        save_settings(self.settings)
        self.after(50, self.apply_tree_theme)

    def open_settings(self):
        dlg = ctk.CTkToplevel(self)
        dlg.title("設定")
        dlg.geometry("380x230")
        dlg.resizable(False, False)
        dlg.transient(self)
        dlg.after(100, dlg.grab_set)
        ctk.CTkLabel(dlg, text="テーマ").grid(row=0, column=0, padx=16, pady=(20, 8), sticky="w")
        names = {"システム": "system", "ライト": "light", "ダーク": "dark"}
        rev = {v: k for k, v in names.items()}
        seg = ctk.CTkSegmentedButton(dlg, values=list(names), command=lambda v: self.set_theme(names[v]))
        seg.set(rev[self.settings.get("theme", "system")])
        seg.grid(row=0, column=1, padx=16, pady=(20, 8), sticky="e")
        ctk.CTkLabel(dlg, text="データフォルダ").grid(row=1, column=0, padx=16, pady=8, sticky="w")
        ctk.CTkButton(dlg, text="開く", width=80,
                      command=lambda: __import__("os").startfile(DATA_DIR)).grid(row=1, column=1, padx=16, sticky="e")
        ctk.CTkLabel(dlg, text=str(DATA_DIR), text_color="gray", wraplength=340,
                     justify="left").grid(row=2, column=0, columnspan=2, padx=16, sticky="w")
        ctk.CTkButton(dlg, text="閉じる", width=90, command=dlg.destroy).grid(
            row=3, column=0, columnspan=2, pady=20)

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

    # ---------- data ops ----------
    def visible(self):
        q = self.q.get().strip().lower()
        t, st = self.f_type.get(), self.f_status.get()
        out = []
        for i in self.store.items:
            if t != "すべて" and i["type"] != t:
                continue
            if st != "すべて" and i["status"] != st:
                continue
            if q and q not in " ".join((i["name"], i["vendor"], i["memo"], i["type"])).lower():
                continue
            out.append(i)
        out.sort(key=lambda i: i[self.sort_key].lower(), reverse=self.sort_rev)
        return out

    def refresh(self):
        self.tree.delete(*self.tree.get_children())
        rows = self.visible()
        for i in rows:
            vals = [i[k].replace("\n", " ") for k, _, _ in COLUMNS]
            self.tree.insert("", "end", iid=i["id"], values=vals,
                             tags=("wish",) if i["status"] == STATUSES[1] else ())
        for key, label, _ in COLUMNS:
            mark = (" ▼" if self.sort_rev else " ▲") if key == self.sort_key else ""
            self.tree.heading(key, text=label + mark)
        self.count.configure(text=f"{len(rows)} / {len(self.store.items)} 件")

    def sort_by(self, key):
        self.sort_rev = not self.sort_rev if key == self.sort_key else False
        self.sort_key = key
        self.refresh()

    def selected(self):
        sel = self.tree.selection()
        return next((i for i in self.store.items if i["id"] == sel[0]), None) if sel else None

    def add_item(self):
        def ok(d):
            d["id"] = uuid.uuid4().hex
            self.store.items.append(d)
            self.commit()
        EditDialog(self, None, ok)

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
        if item and messagebox.askyesno("削除確認", f"「{item['name']}」を削除しますか？"):
            self.store.items.remove(item)
            self.commit()

    def open_url(self):
        item = self.selected()
        if not item:
            return
        if item["url"]:
            webbrowser.open(item["url"])
        else:
            messagebox.showinfo("URLなし", "この項目にはURLが登録されていません。")

    def commit(self):
        try:
            self.store.save()
        except OSError as e:
            messagebox.showerror("保存エラー", str(e))
        self.refresh()

    # ---------- import / export ----------
    def do_import(self):
        p = filedialog.askopenfilename(filetypes=[("JSON/CSV", "*.json *.csv")])
        if not p:
            return
        try:
            n = self.store.import_file(p)
        except Exception as e:  # noqa: BLE001
            messagebox.showerror("エラー", str(e))
            return
        self.commit()
        messagebox.showinfo("インポート", f"{n} 件追加しました（重複はスキップ）。")

    def show_export_menu(self):
        m = tk.Menu(self, tearoff=0)
        m.add_command(label="JSON で保存", command=lambda: self.do_export(False))
        m.add_command(label="CSV で保存", command=lambda: self.do_export(True))
        b = self.export_btn
        m.tk_popup(b.winfo_rootx(), b.winfo_rooty() + b.winfo_height())

    def do_export(self, csv_mode):
        ext = ".csv" if csv_mode else ".json"
        p = filedialog.asksaveasfilename(defaultextension=ext, initialfile="audiocatalog",
                                         filetypes=[(ext[1:].upper(), "*" + ext)])
        if not p:
            return
        try:
            (self.store.export_csv if csv_mode else self.store.export_json)(p)
        except OSError as e:
            messagebox.showerror("エラー", str(e))


if __name__ == "__main__":
    App().mainloop()
