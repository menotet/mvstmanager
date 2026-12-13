"""VST & サンプル管理アプリ (仮実装) - customtkinter + JSON"""
import csv
import json
import os
import re
import shutil
import threading
import urllib.request
import uuid
import webbrowser
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
import tkinter as tk

import customtkinter as ctk

DATA_DIR = Path.home() / "Documents" / "AudioCatalog"
DATA_FILE = DATA_DIR / "items.json"
BACKUP_DIR = DATA_DIR / "backups"
MAX_BACKUPS = 10

TYPES = ["VST音源", "VSTエフェクト", "Sample"]
# 旧データ・CSV の表記ゆれ → 現行の種別 (旧 "VST" は音源扱い)
TYPE_ALIASES = {"vst": "VST音源", "vsti": "VST音源", "instrument": "VST音源", "音源": "VST音源",
                "effect": "VSTエフェクト", "fx": "VSTエフェクト", "エフェクト": "VSTエフェクト"}
STATUSES = ["所有済み", "ウィッシュリスト"]
ACQUISITIONS = ["購入", "期間限定無料", "無料"]
FIELDS = ["name", "vendor", "site", "type", "acquisition", "status", "purchase_date", "url", "memo"]
COLUMNS = [  # key, 見出し, 幅
    ("name", "名前", 220),
    ("vendor", "メーカー", 130),
    ("site", "管理サイト", 130),
    ("type", "種別", 110),
    ("acquisition", "入手", 100),
    ("status", "状態", 110),
    ("dl", "導入", 80),
    ("purchase_date", "購入日", 90),
    ("url", "URL", 220),
    ("memo", "メモ", 220),
]


CONFIG_DIR = Path(__file__).resolve().parent / "config"
SETTINGS_FILE = CONFIG_DIR / "settings.json"
LEGACY_SETTINGS_FILE = DATA_DIR / "settings.json"  # 旧保存先 (初回のみ移行)

SCAN_MAX_DEPTH = 6
SCAN_MAX_ENTRIES = 300_000
# これらの拡張子のフォルダはプラグイン本体なので中には入らない
SCAN_LEAF_DIR_SUFFIXES = {".vst3", ".vst", ".component", ".aaxplugin", ".app"}
DL_YES, DL_NO = "✔ 導入済", "未導入"


def norm_name(s: str) -> str:
    """照合用に小文字化し、記号・空白を除去"""
    return re.sub(r"[\W_]+", "", s.lower())


def scan_folders(paths: list[str]) -> str:
    """フォルダ配下のファイル/フォルダ名(拡張子除く)を正規化して改行区切りで返す"""
    names: set[str] = set()
    stack = [(Path(p), 0) for p in paths]
    count = 0
    while stack and count < SCAN_MAX_ENTRIES:
        folder, depth = stack.pop()
        try:
            with os.scandir(folder) as it:
                for e in it:
                    count += 1
                    stem, suffix = os.path.splitext(e.name)
                    try:
                        is_dir = e.is_dir(follow_symlinks=False)
                    except OSError:
                        continue
                    keep_ext = is_dir and suffix.lower() not in SCAN_LEAF_DIR_SUFFIXES
                    n = norm_name(e.name if keep_ext else stem)
                    if n:
                        names.add(n)
                    if is_dir and suffix.lower() not in SCAN_LEAF_DIR_SUFFIXES and depth < SCAN_MAX_DEPTH:
                        stack.append((Path(e.path), depth + 1))
        except OSError:
            continue  # 権限なし・消えたフォルダ等はスキップ
    return "\n".join(names)


def load_settings() -> dict:
    for f in (SETTINGS_FILE, LEGACY_SETTINGS_FILE):
        try:
            return json.loads(f.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
    return {}


def save_settings(d: dict):
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    SETTINGS_FILE.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")


FETCH_TIMEOUT = 10
FETCH_MAX_BYTES = 1024 * 1024  # 1MB
FETCH_UA = "Mozilla/5.0 (compatible; AudioCatalog/1.0)"


class _MetaParser(HTMLParser):
    """<title> と og:/description メタ情報だけを拾う軽量パーサ"""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.meta: dict[str, str] = {}
        self.title = ""
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "title":
            self._in_title = True
        elif tag == "meta":
            key = (a.get("property") or a.get("name") or "").lower()
            if key and a.get("content"):
                self.meta.setdefault(key, a["content"].strip())

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data


def fetch_page_info(url: str) -> dict:
    """URLのページから name / vendor / memo の候補を取得する。失敗時は例外。"""
    if not url.lower().startswith(("http://", "https://")):
        raise ValueError("URLは http:// または https:// で始めてください。")
    req = urllib.request.Request(url, headers={"User-Agent": FETCH_UA, "Accept-Language": "ja,en;q=0.8"})
    with urllib.request.urlopen(req, timeout=FETCH_TIMEOUT) as res:
        raw = res.read(FETCH_MAX_BYTES)
        charset = res.headers.get_content_charset()
    if not charset:
        m = re.search(rb'charset=["\']?([\w-]+)', raw[:4096], re.I)
        charset = m.group(1).decode("ascii") if m else "utf-8"
    try:
        html = raw.decode(charset, errors="replace")
    except LookupError:
        html = raw.decode("utf-8", errors="replace")

    p = _MetaParser()
    p.feed(html)
    clean = lambda s: re.sub(r"\s+", " ", s).strip()  # noqa: E731
    name = clean(p.meta.get("og:title") or p.title)
    site = clean(p.meta.get("og:site_name") or p.meta.get("application-name") or "")
    memo = clean(p.meta.get("og:description") or p.meta.get("description") or "")
    return {"name": name, "site": site, "memo": memo}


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
        d["type"] = TYPE_ALIASES.get(d["type"].strip().lower(), d["type"])
        if d["type"] not in TYPES:
            d["type"] = TYPES[0]
        if d["status"] not in STATUSES:
            d["status"] = STATUSES[0]
        if d["acquisition"] not in ACQUISITIONS:
            d["acquisition"] = ACQUISITIONS[0]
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
    def __init__(self, master, item: dict | None, on_ok, autofetch: bool = False):
        super().__init__(master)
        self.title("項目を編集" if item and item.get("id") else "項目を追加")
        self.geometry("480x620")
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
        self.acq = ctk.CTkSegmentedButton(self, values=ACQUISITIONS)
        self.acq.set(self.item.get("acquisition", ACQUISITIONS[0]))
        self._row(4, "入手", self.acq)
        self.status = ctk.CTkSegmentedButton(self, values=STATUSES)
        self.status.set(self.item.get("status", STATUSES[0]))
        self._row(5, "状態", self.status)
        self.date = self._entry(6, "購入日", "purchase_date", placeholder="YYYY-MM-DD")
        url_row = ctk.CTkFrame(self, fg_color="transparent")
        url_row.grid_columnconfigure(0, weight=1)
        self.url = ctk.CTkEntry(url_row, placeholder_text="https://...")
        self.url.insert(0, self.item.get("url", ""))
        self.url.grid(row=0, column=0, sticky="ew")
        self.fetch_btn = ctk.CTkButton(url_row, text="取得", width=60, command=self.fetch_from_url)
        self.fetch_btn.grid(row=0, column=1, padx=(6, 0))
        self.fetch_msg = ctk.CTkLabel(url_row, text="", text_color="gray", anchor="w")
        self.fetch_msg.grid(row=1, column=0, columnspan=2, sticky="w")
        self._row(7, "URL", url_row)
        self.memo = ctk.CTkTextbox(self, height=130)
        self.memo.insert("1.0", self.item.get("memo", ""))
        self._row(8, "メモ", self.memo)

        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=9, column=0, columnspan=2, pady=16)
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
            "type": self.type.get(), "acquisition": self.acq.get(),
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
        self.scan_blob: str | None = None  # None = 未スキャン
        self.scan_gen = 0

        self._build_toolbar()
        self._build_table()
        self._build_footer()
        self.refresh()
        self.after(300, self.start_scan)

    # ---------- UI ----------
    def _build_toolbar(self):
        # --- 従来型のプルダウンメニューバー ---
        mb = tk.Menu(self)
        m_file = tk.Menu(mb, tearoff=0)
        m_file.add_command(label="インポート...", command=self.do_import)
        m_file.add_separator()
        m_file.add_command(label="JSON でエクスポート...", command=lambda: self.do_export(False))
        m_file.add_command(label="CSV でエクスポート...", command=lambda: self.do_export(True))
        m_file.add_separator()
        m_file.add_command(label="終了", command=self.destroy)
        mb.add_cascade(label="ファイル(F)", menu=m_file, underline=5)

        m_edit = tk.Menu(mb, tearoff=0)
        m_edit.add_command(label="追加", command=self.add_item)
        m_edit.add_command(label="編集", command=self.edit_item)
        m_edit.add_command(label="URLを開く", command=self.open_url)
        m_edit.add_separator()
        m_edit.add_command(label="削除", command=self.delete_item)
        mb.add_cascade(label="編集(E)", menu=m_edit, underline=3)

        m_set = tk.Menu(mb, tearoff=0)
        m_theme = tk.Menu(m_set, tearoff=0)
        self.theme_var = tk.StringVar(value=self.settings.get("theme", "system"))
        for label, mode in (("システム", "system"), ("ライト", "light"), ("ダーク", "dark")):
            m_theme.add_radiobutton(label=label, value=mode, variable=self.theme_var,
                                    command=lambda m=mode: self.set_theme(m))
        m_set.add_cascade(label="テーマ", menu=m_theme)
        m_set.add_command(label="環境設定...", command=self.open_settings)
        mb.add_cascade(label="設定(S)", menu=m_set, underline=3)
        self.configure(menu=mb)

        # --- 検索・フィルタ ---
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.pack(fill="x", padx=12, pady=(10, 4))
        self.q = ctk.StringVar()
        self.q.trace_add("write", lambda *_: self.refresh())
        ctk.CTkEntry(bar, textvariable=self.q, width=260,
                     placeholder_text="検索（名前・メーカー・サイト・メモ）").pack(side="left")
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
        self.bind("<Control-v>", self.on_paste)
        self.apply_tree_theme()

    def _build_footer(self):
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.pack(fill="x", padx=16, pady=(6, 14))
        ctk.CTkButton(bar, text="追加", width=80, command=self.add_item).pack(side="left")
        ctk.CTkButton(bar, text="編集", width=80, command=self.edit_item).pack(side="left", padx=8)
        ctk.CTkButton(bar, text="URLを開く", width=110, command=self.open_url).pack(side="left")
        ctk.CTkButton(bar, text="削除", width=80, fg_color="#c0392b", hover_color="#962d22",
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
        dlg = ctk.CTkToplevel(self)
        dlg.title("設定")
        dlg.geometry("480x460")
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

        # --- 導入済みスキャン対象フォルダ ---
        dlg.grid_columnconfigure(0, weight=1)
        dlg.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(dlg, text="導入済み判定のスキャン対象フォルダ").grid(
            row=3, column=0, columnspan=2, padx=16, pady=(16, 4), sticky="w")
        pf = ctk.CTkFrame(dlg)
        pf.grid(row=4, column=0, columnspan=2, padx=16, sticky="ew")
        pf.grid_columnconfigure(0, weight=1)

        def render():
            for w in pf.winfo_children():
                w.destroy()
            paths = self.settings.get("scan_paths", [])
            if not paths:
                ctk.CTkLabel(pf, text="未設定（VST3フォルダやサンプルフォルダを追加）",
                             text_color="gray").grid(row=0, column=0, padx=8, pady=8, sticky="w")
            for r, p in enumerate(paths):
                ctk.CTkLabel(pf, text=p, anchor="w", wraplength=360, justify="left").grid(
                    row=r, column=0, padx=8, pady=2, sticky="w")
                ctk.CTkButton(pf, text="✕", width=28, fg_color="gray40", hover_color="#962d22",
                              command=lambda p=p: change(remove=p)).grid(row=r, column=1, padx=4, pady=2)

        def change(add=None, remove=None):
            paths = list(self.settings.get("scan_paths", []))
            if add and add not in paths:
                paths.append(add)
            if remove in paths:
                paths.remove(remove)
            self.settings["scan_paths"] = paths
            save_settings(self.settings)
            render()
            self.start_scan()

        def add_folder():
            d = filedialog.askdirectory(parent=dlg)
            if d:
                change(add=str(Path(d)))

        bf = ctk.CTkFrame(dlg, fg_color="transparent")
        bf.grid(row=5, column=0, columnspan=2, padx=16, pady=8, sticky="w")
        ctk.CTkButton(bf, text="フォルダ追加", width=120, command=add_folder).pack(side="left")
        ctk.CTkButton(bf, text="再スキャン", width=100, command=self.start_scan).pack(side="left", padx=8)
        render()
        ctk.CTkButton(dlg, text="閉じる", width=90, command=dlg.destroy).grid(
            row=6, column=0, columnspan=2, pady=16)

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
        self.scan_label.configure(text="スキャン中…")

        def work():
            blob = scan_folders(paths)
            try:
                self.after(0, lambda: self._on_scanned(gen, blob, len(paths)))
            except (tk.TclError, RuntimeError):
                pass  # 終了済み

        threading.Thread(target=work, daemon=True).start()

    def _on_scanned(self, gen, blob, n_paths):
        if gen != self.scan_gen:
            return  # 新しいスキャンが始まっている
        self.scan_blob = blob
        self.scan_label.configure(text=f"{n_paths} フォルダをスキャン済み")
        self.refresh()

    def dl_state(self, item: dict) -> str:
        if self.scan_blob is None:
            return ""
        name, vendor = norm_name(item["name"]), norm_name(item["vendor"])
        cands = {name}
        if vendor and name.startswith(vendor):
            cands.add(name[len(vendor):])  # 「メーカー名＋製品名」→ 製品名だけでも照合
        return DL_YES if any(len(c) >= 3 and c in self.scan_blob for c in cands) else DL_NO

    def cell(self, item: dict, key: str) -> str:
        return self.dl_state(item) if key == "dl" else item[key]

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
            if q and q not in " ".join((i["name"], i["vendor"], i["site"], i["memo"], i["type"])).lower():
                continue
            out.append(i)
        out.sort(key=lambda i: self.cell(i, self.sort_key).lower(), reverse=self.sort_rev)
        return out

    def refresh(self):
        self.tree.delete(*self.tree.get_children())
        rows = self.visible()
        for i in rows:
            vals = [self.cell(i, k).replace("\n", " ") for k, _, _ in COLUMNS]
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

        def ok(d):
            d["id"] = uuid.uuid4().hex
            self.store.items.append(d)
            self.commit()
        EditDialog(self, {"url": url}, ok, autofetch=True)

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
