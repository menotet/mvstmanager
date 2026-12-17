"""Extract product name candidates from a management site page (select-all copied text)"""
import re

# Words that tend to appear on the line after a product name; the line just before one starting with these is taken as the product name
ANCHOR = re.compile(
    r"^(serial(\s*number)?|license|licence|download|install|activate|register|product\s*key|"
    r"シリアル|ライセンス|ダウンロード|インストール|アクティベート|認証|登録)",
    re.I)
# Noise such as navigation text
NOISE = {"orders", "profile", "my products", "my subscriptions", "loyalty program", "support",
         "need help?", "add a serial number", "install & activate", "log out", "sign out", "account",
         "注文履歴", "プロフィール", "マイプロダクト", "マイページ", "ログアウト", "サポート", "ヘルプ"}
MAX_LEN = 80


def _is_name(line: str) -> bool:
    low = line.lower()
    if not line or low in NOISE or ANCHOR.match(line):
        return False
    if len(line) > MAX_LEN or re.match(r"^(sn|key)[-:\s]", line, re.I):
        return False
    if re.search(r"(\.|。|\?|？)\s*$", line) or re.search(r"https?://", line):
        return False
    return True


def extract_product_names(text: str) -> list[str]:
    lines = [ln.strip() for ln in text.replace("\r", "").split("\n")]
    lines = [ln for ln in lines if ln]
    names: list[str] = []

    def add(n):
        if n not in names:
            names.append(n)

    # 1) Pick names from the pattern "product name -> Serial number / Download ..."
    for i, ln in enumerate(lines):
        if i and ANCHOR.match(ln) and _is_name(lines[i - 1]):
            add(lines[i - 1])
    if names:
        return names
    # 2) With no clue, offer every short name-like line as a candidate (the user picks by hand)
    for ln in lines:
        if _is_name(ln):
            add(ln)
    return names
