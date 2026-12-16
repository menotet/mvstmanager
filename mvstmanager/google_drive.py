"""Google ドライブ(appDataFolder)への保存: OAuth ログイン + REST。標準ライブラリのみ

- OAuth 2.0 の「インストール済みアプリ」方式 (ループバック + PKCE)。パスワードは Google のページで入力し、
  このアプリには渡らない。保存するのは更新トークンのみ (config/google_token.json)。
- 使うスコープは drive.appdata (このアプリ専用の隠し領域だけ。利用者のドライブの他のファイルは見えない)。
- OAuth クライアント情報 (client_id / client_secret) は config/google_oauth.json か環境変数で与える。
"""
import base64
import hashlib
import json
import os
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer

from .constants import CONFIG_DIR

OAUTH_FILE = CONFIG_DIR / "google_oauth.json"
TOKEN_FILE = CONFIG_DIR / "google_token.json"
SCOPES = "https://www.googleapis.com/auth/drive.appdata openid email"
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
REVOKE_URL = "https://oauth2.googleapis.com/revoke"
USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"
DRIVE_URL = "https://www.googleapis.com/drive/v3"
UPLOAD_URL = "https://www.googleapis.com/upload/drive/v3"
TIMEOUT = 30


class GoogleError(Exception):
    pass


# ---------- 設定 / トークン ----------
def client_config() -> tuple[str, str] | None:
    cid, secret = os.environ.get("GOOGLE_CLIENT_ID", ""), os.environ.get("GOOGLE_CLIENT_SECRET", "")
    if not cid:
        try:
            d = json.loads(OAUTH_FILE.read_text(encoding="utf-8"))
            cid, secret = d.get("client_id", ""), d.get("client_secret", "")
        except (OSError, ValueError, AttributeError):
            return None
    return (cid, secret) if cid else None


def is_configured() -> bool:
    return client_config() is not None


def _load_token() -> dict:
    try:
        return json.loads(TOKEN_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _save_token(d: dict):
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    TOKEN_FILE.write_text(json.dumps(d, indent=2), encoding="utf-8")


def account_email() -> str:
    """ログイン中なら Google アカウントのメールアドレス、未ログインなら空文字"""
    tok = _load_token()
    return tok.get("email", "") or ("?" if tok.get("refresh_token") else "")


def is_logged_in() -> bool:
    return bool(_load_token().get("refresh_token"))


# ---------- HTTP ----------
def _request(method: str, url: str, *, headers: dict | None = None, data: bytes | None = None) -> bytes:
    req = urllib.request.Request(url, data=data, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as res:
            return res.read()
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")[:300]
        raise GoogleError(f"HTTP {e.code}: {body}") from e
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise GoogleError(str(getattr(e, "reason", e))) from e


def _form(url: str, fields: dict) -> dict:
    body = urllib.parse.urlencode(fields).encode()
    raw = _request("POST", url, headers={"Content-Type": "application/x-www-form-urlencoded"}, data=body)
    return json.loads(raw)


# ---------- ログイン / ログアウト ----------
_access: dict = {"token": "", "exp": 0.0}


def access_token() -> str:
    """有効なアクセストークン (期限切れなら更新トークンで取り直す)"""
    if _access["token"] and time.time() < _access["exp"] - 60:
        return _access["token"]
    refresh = _load_token().get("refresh_token")
    cfg = client_config()
    if not refresh or not cfg:
        raise GoogleError("not signed in")
    res = _form(TOKEN_URL, {"client_id": cfg[0], "client_secret": cfg[1], "refresh_token": refresh,
                            "grant_type": "refresh_token"})
    _access.update(token=res["access_token"], exp=time.time() + int(res.get("expires_in", 3600)))
    return _access["token"]


def make_pkce() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    return verifier, challenge


def login(open_browser=webbrowser.open, timeout: int = 180) -> str:
    """ブラウザで Google にログインし、メールアドレスを返す (ブロックするのでスレッドから呼ぶ)"""
    cfg = client_config()
    if not cfg:
        raise GoogleError("OAuth client is not configured")
    verifier, challenge = make_pkce()
    state = secrets.token_urlsafe(16)
    result: dict = {}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            if q.get("state", [""])[0] == state:
                result["code"] = q.get("code", [""])[0]
                result["error"] = q.get("error", [""])[0]
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write("<html><body><p>認証が完了しました。このタブを閉じてアプリに戻ってください。"
                             "<br>Done. You can close this tab and return to the app.</p></body></html>".encode())

        def log_message(self, *a):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    server.timeout = timeout
    redirect = f"http://127.0.0.1:{server.server_port}"
    url = AUTH_URL + "?" + urllib.parse.urlencode({
        "client_id": cfg[0], "redirect_uri": redirect, "response_type": "code", "scope": SCOPES,
        "code_challenge": challenge, "code_challenge_method": "S256", "state": state,
        "access_type": "offline", "prompt": "consent"})
    open_browser(url)
    try:
        server.handle_request()  # 1回だけ待つ (timeout で打ち切り)
    finally:
        server.server_close()
    if result.get("error") or not result.get("code"):
        raise GoogleError(result.get("error") or "sign-in timed out")
    res = _form(TOKEN_URL, {"client_id": cfg[0], "client_secret": cfg[1], "code": result["code"],
                            "redirect_uri": redirect, "grant_type": "authorization_code",
                            "code_verifier": verifier})
    if "refresh_token" not in res:
        raise GoogleError("no refresh token returned")
    _access.update(token=res["access_token"], exp=time.time() + int(res.get("expires_in", 3600)))
    try:
        info = json.loads(_request("GET", USERINFO_URL, headers={"Authorization": "Bearer " + res["access_token"]}))
        email = info.get("email", "")
    except (GoogleError, ValueError):
        email = ""
    _save_token({"refresh_token": res["refresh_token"], "email": email})
    return email


def login_async(widget, on_done, open_browser=webbrowser.open):
    """UI をブロックしないログイン。on_done(email, error) を UI スレッドで呼ぶ"""
    def work():
        try:
            email, err = login(open_browser), None
        except GoogleError as e:
            email, err = "", e
        try:
            widget.after(0, lambda: on_done(email, err))
        except RuntimeError:
            pass
    threading.Thread(target=work, daemon=True).start()


def logout():
    tok = _load_token().get("refresh_token")
    if tok:
        try:  # 失効はベストエフォート (失敗してもローカルのトークンは消す)
            _form(REVOKE_URL, {"token": tok})
        except GoogleError:
            pass
    TOKEN_FILE.unlink(missing_ok=True)
    _access.update(token="", exp=0.0)


# ---------- Drive (appDataFolder) ----------
def _auth() -> dict:
    return {"Authorization": "Bearer " + access_token()}


def list_files(prefix: str = "") -> list[dict]:
    """appDataFolder 内のファイル [{id, name, modifiedTime}]"""
    files, page = [], ""
    while True:
        params = {"spaces": "appDataFolder", "pageSize": "100", "fields": "nextPageToken,files(id,name,modifiedTime)"}
        if prefix:
            params["q"] = f"name contains '{prefix}'"
        if page:
            params["pageToken"] = page
        res = json.loads(_request("GET", f"{DRIVE_URL}/files?" + urllib.parse.urlencode(params), headers=_auth()))
        files += [f for f in res.get("files", []) if f["name"].startswith(prefix)]
        page = res.get("nextPageToken", "")
        if not page:
            return files


def _multipart(meta: dict, content: bytes) -> tuple[bytes, str]:
    b = "----audiocatalog" + secrets.token_hex(8)
    body = (f"--{b}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n".encode()
            + json.dumps(meta).encode() + f"\r\n--{b}\r\nContent-Type: application/json\r\n\r\n".encode()
            + content + f"\r\n--{b}--".encode())
    return body, f"multipart/related; boundary={b}"


def upload(name: str, content: bytes) -> str:
    """同名ファイルがあれば上書き、なければ作成。ファイル ID を返す"""
    existing = next((f for f in list_files(name) if f["name"] == name), None)
    if existing:
        body, ctype = _multipart({}, content)
        url = f"{UPLOAD_URL}/files/{existing['id']}?uploadType=multipart"
        method = "PATCH"
    else:
        body, ctype = _multipart({"name": name, "parents": ["appDataFolder"]}, content)
        url, method = f"{UPLOAD_URL}/files?uploadType=multipart", "POST"
    res = _request(method, url, headers={**_auth(), "Content-Type": ctype}, data=body)
    return json.loads(res).get("id", "")


def download(file_id: str) -> bytes:
    return _request("GET", f"{DRIVE_URL}/files/{urllib.parse.quote(file_id)}?alt=media", headers=_auth())


def delete(file_id: str):
    _request("DELETE", f"{DRIVE_URL}/files/{urllib.parse.quote(file_id)}", headers=_auth())
