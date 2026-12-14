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

# 保存ファイルの中身は英語表記が正本。日本語表示は i18n.py で対応づける。
TYPES = ["VST Instrument", "VST Effect", "Sample"]
# 旧データ・CSV の表記ゆれ → 現行の種別 (旧 "VST" は音源扱い)
TYPE_ALIASES = {"vst": "VST Instrument", "vsti": "VST Instrument", "instrument": "VST Instrument",
                "effect": "VST Effect", "fx": "VST Effect"}
STATUSES = ["Owned", "Wishlist"]
ACQUISITIONS = ["Purchased", "Limited-time free", "Free"]
# カテゴリ・音楽ジャンルは自由入力。入力欄の候補 (英語の正本, 日本語表示)
CATEGORY_PAIRS = [
    ("Synth", "シンセ"), ("Drums", "ドラム"), ("Piano/Keys", "ピアノ/鍵盤"), ("Guitar/Bass", "ギター/ベース"),
    ("Vocals", "ボーカル"), ("EQ", "EQ"), ("Compressor/Dynamics", "コンプ/ダイナミクス"),
    ("Reverb/Delay", "リバーブ/ディレイ"), ("Distortion", "ディストーション"), ("Mastering", "マスタリング"),
    ("Utility", "ユーティリティ"), ("Loops", "ループ"), ("One-shots", "ワンショット")]
GENRE_PAIRS = [
    ("EDM", "EDM"), ("House", "ハウス"), ("Techno", "テクノ"), ("Trance", "トランス"),
    ("Drum & Bass", "ドラムンベース"), ("Dubstep", "ダブステップ"), ("Hip-hop", "ヒップホップ"), ("Trap", "トラップ"),
    ("R&B", "R&B"), ("Pop", "ポップ"), ("Rock", "ロック"), ("Metal", "メタル"), ("Jazz", "ジャズ"),
    ("Funk", "ファンク"), ("Lo-fi", "ローファイ"), ("Ambient", "アンビエント"),
    ("Cinematic", "シネマティック"), ("World", "ワールド"), ("Orchestral", "オーケストラ")]
CATEGORY_PRESETS = [en for en, _ in CATEGORY_PAIRS]
GENRE_PRESETS = [en for en, _ in GENRE_PAIRS]
FIELDS = ["name", "vendor", "site", "bundle", "type", "category", "genre", "acquisition", "status", "purchase_date", "url", "memo"]
COLUMNS = [  # key, 幅 (見出しは i18n の col.<key>)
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
