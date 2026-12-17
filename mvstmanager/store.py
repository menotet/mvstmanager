"""Saving, loading, backing up, importing and exporting item data"""
import csv
import json
import shutil
import uuid
from datetime import datetime
from pathlib import Path
from tkinter import messagebox

from .i18n import t, to_canon
from .constants import (ACQUISITIONS, BACKUP_DIR, DATA_DIR, DATA_FILE, FIELDS, MAX_BACKUPS,
                        STATUSES, TYPE_ALIASES, TYPES)


# Fields whose legacy Japanese values are converted to the English canonical form
CANON_FIELDS = {"type", "category", "genre", "acquisition", "status"}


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
                messagebox.showwarning(t("load.err_title"), t("load.restore"))
                data = json.loads(bak.read_text(encoding="utf-8"))
            else:
                messagebox.showerror(t("load.err_title"), t("load.fail"))
                return
        raw = data["items"] if isinstance(data, dict) else data
        self.items = [self.normalize(i) for i in raw]

    @staticmethod
    def normalize(i: dict) -> dict:
        d = {k: to_canon(str(i.get(k, "") or "").strip()) if k in CANON_FIELDS else str(i.get(k, "") or "")
             for k in FIELDS}
        d["id"] = i.get("id") or uuid.uuid4().hex
        d["type"] = TYPE_ALIASES.get(d["type"].strip().lower(), d["type"])
        if d["type"] not in TYPES:
            d["type"] = TYPES[0]
        if d["status"] not in STATUSES:
            d["status"] = STATUSES[0]
        if d["acquisition"] not in ACQUISITIONS:
            d["acquisition"] = ACQUISITIONS[0]
        return d

    def replace_items(self, raw: list[dict]):
        """Replace all items, e.g. from a backup (the caller saves)"""
        self.items = [self.normalize(i) for i in raw]

    def add(self, fields: dict):
        fields["id"] = uuid.uuid4().hex
        self.items.append(fields)

    def add_many(self, rows: list[dict]) -> int:
        """Add items, skipping duplicates by name + vendor, and return the number added"""
        existing = {(i["name"].lower(), i["vendor"].lower(), i["bundle"].lower()) for i in self.items}
        added = 0
        for r in rows:
            key = (r["name"].lower(), r["vendor"].lower(), r["bundle"].lower())
            if key in existing:
                continue
            existing.add(key)
            self.add(dict(r))
            added += 1
        return added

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
        existing = {(i["name"].lower(), i["vendor"].lower(), i["bundle"].lower()) for i in self.items}
        added = 0
        for r in raw:
            it = self.normalize(r)
            it["id"] = uuid.uuid4().hex
            if not it["name"] or (it["name"].lower(), it["vendor"].lower(), it["bundle"].lower()) in existing:
                continue
            self.items.append(it)
            existing.add((it["name"].lower(), it["vendor"].lower(), it["bundle"].lower()))
            added += 1
        return added
