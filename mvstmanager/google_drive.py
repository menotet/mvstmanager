"""Saving to Google Drive (appDataFolder): OAuth login + REST. Standard library only.

- OAuth 2.0 "installed app" flow (loopback + PKCE). The password is entered on Google's page and never
  reaches this app. Only the refresh token is stored (config/google_token.json).
- The scope is drive.appdata (a hidden area dedicated to this app; other files in the user's Drive are not visible).
- The OAuth client info (client_id / client_secret) comes from config/google_oauth.json or environment variables.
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

from .constants import BUNDLED_DIR, CONFIG_DIR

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


# ---------- Settings / token ----------
def client_config() -> tuple[str, str] | None:
    cid, secret = os.environ.get("GOOGLE_CLIENT_ID", ""), os.environ.get("GOOGLE_CLIENT_SECRET", "")
    if not cid:
        # The user's own file wins over the one bundled into a distributed build
        for f in (OAUTH_FILE, BUNDLED_DIR / "config" / "google_oauth.json" if BUNDLED_DIR else None):
            if f is None:
                continue
            try:
                d = json.loads(f.read_text(encoding="utf-8"))
                cid, secret = d.get("client_id", ""), d.get("client_secret", "")
            except (OSError, ValueError, AttributeError):
                continue
            if cid:
                break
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
    """The Google account's email address if signed in, otherwise an empty string"""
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


# ---------- Login / logout ----------
_access: dict = {"token": "", "exp": 0.0}


def access_token() -> str:
    """A valid access token (re-obtained with the refresh token if expired)"""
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
    """Sign in to Google in the browser and return the email address (blocks, so call it from a thread)"""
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
        server.handle_request()  # Wait for a single request (give up on timeout)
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
    """Non-blocking login. Calls on_done(email, error) on the UI thread."""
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
        try:  # Revocation is best effort (the local token is deleted even if it fails)
            _form(REVOKE_URL, {"token": tok})
        except GoogleError:
            pass
    TOKEN_FILE.unlink(missing_ok=True)
    _access.update(token="", exp=0.0)


# ---------- Drive (appDataFolder) ----------
def _auth() -> dict:
    return {"Authorization": "Bearer " + access_token()}


def list_files(prefix: str = "") -> list[dict]:
    """Files in appDataFolder: [{id, name, modifiedTime}]"""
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
    """Overwrite the file of the same name if it exists, otherwise create it. Returns the file ID."""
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
