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
# カテゴリ・音楽ジャンルは自由入力(標準の候補は持たず、入力済みの値だけを候補に出す)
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

# カテゴリ・音楽ジャンルの初期値 (初回起動時に「登録した値」として入る。以後は設定から自由に編集・削除できる)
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
