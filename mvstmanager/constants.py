"""Constants, storage paths and column definitions"""
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FROZEN = bool(getattr(sys, "frozen", False))  # running as a PyInstaller executable
# Read-only files bundled into the executable (e.g. config/google_oauth.json); None when running from source
BUNDLED_DIR = Path(getattr(sys, "_MEIPASS", "")) if FROZEN else None

# Data (user area)
DATA_DIR = Path.home() / "Documents" / "AudioCatalog"
DATA_FILE = DATA_DIR / "items.json"
BACKUP_DIR = DATA_DIR / "backups"
MAX_BACKUPS = 10

# Settings (app side)
# From source: <project>/config. As an executable: per-user folder, because the exe's own folder may be
# read-only or temporary.
if FROZEN:
    CONFIG_DIR = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local") / "mvstmanager" / "config"
else:
    CONFIG_DIR = PROJECT_ROOT / "config"
SETTINGS_FILE = CONFIG_DIR / "settings.json"
EULA_STATE_FILE = CONFIG_DIR / "eula.json"  # Stores only the acceptance state
LEGACY_SETTINGS_FILE = DATA_DIR / "settings.json"  # Legacy location (migrated once)

# Values in saved files are canonical English; Japanese display is mapped in i18n.py.
TYPES = ["VST Instrument", "VST Effect", "Sample"]
# Legacy data / CSV spelling variants -> current type (legacy "VST" is treated as an instrument)
TYPE_ALIASES = {"vst": "VST Instrument", "vsti": "VST Instrument", "instrument": "VST Instrument",
                "effect": "VST Effect", "fx": "VST Effect"}
STATUSES = ["Owned", "Wishlist"]
ACQUISITIONS = ["Purchased", "Limited-time free", "Free"]
# Category and genre are free text (no built-in suggestions; only values already entered are offered)
FIELDS = ["name", "vendor", "site", "bundle", "type", "category", "genre", "acquisition", "status", "purchase_date", "url", "memo"]
COLUMNS = [  # key, width (the heading is i18n's col.<key>)
    ("name", 220),
    ("vendor", 130),
    ("site", 130),
    ("bundle", 150),
    ("type", 110),
    ("category", 110),
    ("genre", 110),
    ("acquisition", 100),
    ("status", 110),
    ("dl", 80),
    ("purchase_date", 90),
    ("url", 220),
    ("memo", 220),
]

# Default categories and genres (registered as "registered values" on first run; freely editable or deletable in settings afterwards)
DEFAULT_VALUES = {
    "category": {
        "ja": ["シンセ", "サンプラー", "ドラム/パーカッション", "ピアノ/鍵盤", "ギター/ベース", "ストリングス/オーケストラ",
               "ボーカル", "EQ", "コンプレッサー", "リバーブ", "ディレイ", "ディストーション/サチュレーション",
               "モジュレーション", "フィルター", "ピッチ補正", "ミキシング/チャンネルストリップ", "マスタリング",
               "メーター/解析", "ユーティリティ", "ループ", "ワンショット", "サウンドエフェクト"],
        "en": ["Synth", "Sampler", "Drums/Percussion", "Piano/Keys", "Guitar/Bass", "Strings/Orchestral",
               "Vocals", "EQ", "Compressor", "Reverb", "Delay", "Distortion/Saturation",
               "Modulation", "Filter", "Pitch correction", "Mixing/Channel strip", "Mastering",
               "Metering/Analysis", "Utility", "Loops", "One-shots", "Sound effects"],
    },
    "genre": {
        "ja": ["EDM", "ハウス", "テクノ", "トランス", "ドラムンベース", "ダブステップ", "フューチャーベース",
               "ヒップホップ", "トラップ", "R&B", "ポップ", "J-POP", "ロック", "メタル", "ジャズ", "ファンク",
               "ディスコ", "レゲエ", "ローファイ", "アンビエント", "シネマティック", "クラシック", "ワールド",
               "オーケストラ"],
        "en": ["EDM", "House", "Techno", "Trance", "Drum & Bass", "Dubstep", "Future Bass",
               "Hip-hop", "Trap", "R&B", "Pop", "J-Pop", "Rock", "Metal", "Jazz", "Funk",
               "Disco", "Reggae", "Lo-fi", "Ambient", "Cinematic", "Classical", "World",
               "Orchestral"],
    },
}
