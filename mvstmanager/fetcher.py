"""URLからページ情報(タイトル等)を取得"""
import re
import urllib.request
from html.parser import HTMLParser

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
    """URLのページから name / site / memo の候補を取得する。失敗時は例外。"""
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
