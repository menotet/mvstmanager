"""Read/write app settings (config/settings.json)"""
import json

from .constants import CONFIG_DIR, LEGACY_SETTINGS_FILE, SETTINGS_FILE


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
