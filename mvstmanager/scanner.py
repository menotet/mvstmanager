"""導入済み判定: フォルダのスキャンと名前照合"""
import os
import re
import threading
import tkinter as tk
from pathlib import Path

SCAN_MAX_DEPTH = 6
SCAN_MAX_ENTRIES = 300_000
# これらの拡張子のフォルダはプラグイン本体なので中には入らない
SCAN_LEAF_DIR_SUFFIXES = {".vst3", ".vst", ".component", ".aaxplugin", ".app"}
DL_YES, DL_NO = "✔ Installed", "Not installed"  # 表示の訳は i18n.py


def vst3_default_dirs() -> list[str]:
    """VST3 の標準インストール先 (存在するものだけ)。VST3 の仕様で場所が決まっている。"""
    pf = os.environ.get("CommonProgramFiles", r"C:\Program Files\Common Files")
    pf86 = os.environ.get("CommonProgramFiles(x86)", r"C:\Program Files (x86)\Common Files")
    local = os.environ.get("LOCALAPPDATA", "")
    cands = [Path(pf) / "VST3", Path(pf86) / "VST3"]
    if local:
        cands.append(Path(local) / "Programs" / "Common" / "VST3")  # ユーザー単位のインストール先
    out: list[str] = []
    for c in cands:
        if c.is_dir() and str(c) not in out:
            out.append(str(c))
    return out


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


def scan_async(widget, paths: list[str], on_done):
    """バックグラウンドでスキャンし、UIスレッドで on_done(blob) を呼ぶ"""
    def work():
        blob = scan_folders(paths)
        try:
            widget.after(0, lambda: on_done(blob))
        except (tk.TclError, RuntimeError):
            pass  # 終了済み
    threading.Thread(target=work, daemon=True).start()


def install_state(blob: str | None, name: str, vendor: str) -> str:
    """blob が None(未スキャン)なら空文字"""
    if blob is None:
        return ""
    n, v = norm_name(name), norm_name(vendor)
    cands = {n}
    if v and n.startswith(v):
        cands.add(n[len(v):])  # 「メーカー名＋製品名」→ 製品名だけでも照合
    return DL_YES if any(len(c) >= 3 and c in blob for c in cands) else DL_NO


def list_vst3_plugins(dirs: list[str], max_depth: int = 2) -> list[dict]:
    """標準の VST3 フォルダから導入済みプラグインを列挙する。
    ベンダー名のサブフォルダ内にあるものはフォルダ名を vendor として返す。"""
    found: dict[str, dict] = {}
    for root in dirs:
        stack = [(Path(root), "", 0)]
        while stack:
            folder, vendor, depth = stack.pop()
            try:
                with os.scandir(folder) as it:
                    entries = list(it)
            except OSError:
                continue
            for e in entries:
                stem, suffix = os.path.splitext(e.name)
                if suffix.lower() == ".vst3":
                    found.setdefault(stem.lower(), {"name": stem, "vendor": vendor, "path": e.path})
                else:
                    try:
                        is_dir = e.is_dir(follow_symlinks=False)
                    except OSError:
                        continue
                    if is_dir and depth < max_depth:
                        stack.append((Path(e.path), vendor or e.name, depth + 1))
    return sorted(found.values(), key=lambda p: p["name"].lower())
