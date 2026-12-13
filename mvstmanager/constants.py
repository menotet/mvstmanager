"""定数・保存先パス・列定義"""
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

# データ(ユーザー領域)
DATA_DIR = Path.home() / "Documents" / "AudioCatalog"
DATA_FILE = DATA_DIR / "items.json"
BACKUP_DIR = DATA_DIR / "backups"
MAX_BACKUPS = 10

# 設定(アプリ側)
CONFIG_DIR = PROJECT_ROOT / "config"
SETTINGS_FILE = CONFIG_DIR / "settings.json"
EULA_STATE_FILE = CONFIG_DIR / "eula.json"  # 同意状態のみ保存
LEGACY_SETTINGS_FILE = DATA_DIR / "settings.json"  # 旧保存先 (初回のみ移行)

TYPES = ["VST音源", "VSTエフェクト", "Sample"]
# 旧データ・CSV の表記ゆれ → 現行の種別 (旧 "VST" は音源扱い)
TYPE_ALIASES = {"vst": "VST音源", "vsti": "VST音源", "instrument": "VST音源", "音源": "VST音源",
                "effect": "VSTエフェクト", "fx": "VSTエフェクト", "エフェクト": "VSTエフェクト"}
# カテゴリは自由入力。入力欄の候補として使う
CATEGORY_PRESETS = ["シンセ", "ドラム", "ピアノ/鍵盤", "ギター/ベース", "ボーカル", "EQ", "コンプ/ダイナミクス",
                 "リバーブ/ディレイ", "ディストーション", "マスタリング", "ユーティリティ", "ループ", "ワンショット"]
# 音楽ジャンルも自由入力(入力欄の候補)
GENRE_PRESETS = ["EDM", "ハウス", "テクノ", "トランス", "ドラムンベース", "ダブステップ", "ヒップホップ", "トラップ",
                 "R&B", "ポップ", "ロック", "メタル", "ジャズ", "ファンク", "ローファイ", "アンビエント",
                 "シネマティック", "ワールド", "オーケストラ"]
CATEGORY_PRESETS_EN = ["Synth", "Drums", "Piano/Keys", "Guitar/Bass", "Vocals", "EQ", "Compressor/Dynamics",
                       "Reverb/Delay", "Distortion", "Mastering", "Utility", "Loops", "One-shots"]
GENRE_PRESETS_EN = ["EDM", "House", "Techno", "Trance", "Drum & Bass", "Dubstep", "Hip-hop", "Trap",
                    "R&B", "Pop", "Rock", "Metal", "Jazz", "Funk", "Lo-fi", "Ambient",
                    "Cinematic", "World", "Orchestral"]
STATUSES = ["所有済み", "ウィッシュリスト"]
ACQUISITIONS = ["購入", "期間限定無料", "無料"]
FIELDS = ["name", "vendor", "site", "type", "category", "genre", "acquisition", "status", "purchase_date", "url", "memo"]
COLUMNS = [  # key, 幅 (見出しは i18n の col.<key>)
    ("name", 220),
    ("vendor", 130),
    ("site", 130),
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
