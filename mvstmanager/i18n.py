"""Display language switching (Japanese / English)

Values in saved data (type, status, etc.) are canonical English; they are translated with tv() only when displaying Japanese.
"""
import ctypes

LANGS = {"ja": "日本語", "en": "English"}
_lang = "ja"

# Canonical stored value (English) -> Japanese display
VALUES_JA = {
    "VST Instrument": "VST音源", "VST Effect": "VSTエフェクト", "Sample": "Sample",
    "Owned": "所有済み", "Wishlist": "ウィッシュリスト",
    "Purchased": "購入", "Limited-time free": "期間限定無料", "Free": "無料",
    "✔ Installed": "✔ 導入済", "Not installed": "未導入",
}
# Japanese spelling -> canonical value (for loading legacy data / CSV)
_JA_TO_CANON = {ja: en for en, ja in VALUES_JA.items() if ja != en}

# key: (Japanese, English)
_S = {
    # --- Columns ---
    "col.name": ("名前", "Name"), "col.vendor": ("メーカー", "Vendor"), "col.site": ("管理サイト", "Site"), "col.bundle": ("バンドル", "Bundle"),
    "col.type": ("種別", "Type"), "col.category": ("カテゴリ", "Category"), "col.genre": ("音楽ジャンル", "Genre"),
    "col.acquisition": ("入手", "Acquired"), "col.status": ("状態", "Status"), "col.dl": ("導入", "Installed"),
    "col.purchase_date": ("購入日", "Purchased on"), "col.url": ("URL", "URL"), "col.memo": ("メモ", "Notes"),
    # --- Menu ---
    "menu.file": ("ファイル", "File"), "menu.edit": ("編集", "Edit"), "menu.settings": ("設定", "Settings"),
    "menu.import": ("インポート...", "Import..."),
    "menu.export_json": ("JSON でエクスポート...", "Export as JSON..."),
    "menu.export_csv": ("CSV でエクスポート...", "Export as CSV..."),
    "menu.quit": ("終了", "Exit"),
    "menu.add": ("追加", "Add"), "menu.bulk_add": ("管理サイトから一括追加...", "Bulk add from a site..."),
    "menu.bundle_add": ("バンドルを追加...", "Add bundle..."),
    "menu.edit_item": ("編集", "Edit"), "menu.open_url": ("URLを開く", "Open URL"), "menu.delete": ("削除", "Delete"),
    "menu.theme": ("テーマ", "Theme"), "menu.language": ("言語 / Language", "Language / 言語"),
    "menu.prefs": ("環境設定...", "Preferences..."),
    "theme.system": ("システム", "System"), "theme.light": ("ライト", "Light"), "theme.dark": ("ダーク", "Dark"),
    # --- Main screen ---
    "search": ("検索", "Search"),
    "search_hint": ("名前・メーカー・サイト・バンドル・カテゴリ・ジャンル・メモ",
                    "name, vendor, site, bundle, category, genre, notes"),
    "filter": ("フィルタ", "Filter"),
    "btn.scan": ("コンテンツをスキャン", "Scan content"), "menu.scan": ("コンテンツをスキャン", "Scan content"),
    "set.vst3": ("標準の VST3 フォルダをスキャンに含める", "Include the default VST3 folders in scans"),
    "set.vst3_none": ("（標準の VST3 フォルダが見つかりません）", "(no default VST3 folder found)"),
    "btn.from_installed": ("導入済みから登録", "Add from installed"),
    "menu.from_installed": ("導入済みから登録...", "Add from installed..."),
    "ins.title": ("導入済みから登録", "Add from installed"),
    "ins.intro": ("標準の VST3 フォルダで見つかった、未登録のプラグインです。チェックしたものを登録します（種別・入手は共通）。",
                  "Unregistered plugins found in the default VST3 folders. Checked ones will be added (type and acquisition are shared)."),
    "ins.folder_col": ("フォルダ", "Folder"),
    "ins.none": ("未登録のプラグインは見つかりませんでした。", "No unregistered plugins were found."),
    "ins.no_dir": ("標準の VST3 フォルダが見つかりません。", "No default VST3 folder was found."),
    "ins.count": ("未登録 {n} 件 / チェック {c} 件", "{n} unregistered / {c} checked"),
    "ins.select_all": ("すべて選択", "Select all"), "ins.apply": ("チェックした項目を登録", "Add checked"),
    "ins.done": ("{n} 件登録しました。", "Added {n} item(s)."),
    "menu.backup": ("クラウドバックアップ...", "Cloud backup..."),
    "set.backup": ("クラウドバックアップ", "Cloud backup"), "set.backup_btn": ("設定...", "Settings..."),
    "menu.update": ("アップデートの確認...", "Check for updates..."),
    "up.title": ("アップデート", "Update"),
    "up.current": ("現在のバージョン: {v}", "Current version: {v}"),
    "up.channel": ("更新チャンネル", "Update channel"),
    "up.release": ("リリース版", "Release"), "up.beta": ("ベータ版", "Beta"),
    "up.channel_note": ("リリース版は git の release ブランチ、ベータ版は beta ブランチから更新します。",
                        "Release updates from the git release branch, Beta from the beta branch."),
    "up.auto": ("起動時に更新を確認する", "Check for updates on startup"),
    "up.check": ("更新を確認", "Check for updates"), "up.apply": ("更新して再起動", "Update and restart"),
    "up.checking": ("確認しています...", "Checking..."),
    "up.latest": ("最新です (ブランチ上のバージョン: {v})", "You are up to date (version on branch: {v})"),
    "up.found": ("新しいバージョン {v} があります。", "A new version {v} is available."),
    "up.found_manual": ("新しいバージョン {v} があります。この場所のファイルには書き込めないため自動更新できません。"
                        "書き込める場所へ移すか、新しいビルドを入手してください。",
                        "A new version {v} is available, but this location is not writable so it cannot update itself. "
                        "Move the app to a writable folder or get the new build."),
    "up.error": ("確認・更新に失敗しました: {e}", "Update check or install failed: {e}"),
    "up.confirm": ("バージョン {v} に更新します。アプリは自動で再起動します。データと設定は変更されません。よろしいですか?",
                   "Update to version {v}? The app will restart. Your data and settings are not changed."),
    "up.applying": ("更新しています...", "Updating..."),
    "up.done": ("バージョン {v} に更新しました。再起動します。", "Updated to version {v}. Restarting."),
    "up.restart_failed": ("再起動に失敗しました。手動で起動し直してください。\n{e}",
                          "Could not restart. Please start the app again manually.\n{e}"),
    "bk.title": ("クラウドバックアップ", "Cloud backup"),
    "bk.intro": ("データ(items.json)のコピーをクラウドに保存します。Google アカウントでログインするか、"
                 "OneDrive・Dropbox などの同期フォルダを指定してください。",
                 "Save a copy of your data (items.json) to the cloud. Sign in with your Google account, "
                 "or choose a sync folder such as OneDrive or Dropbox."),
    "bk.method": ("方式:", "Method:"), "bk.google": ("Google アカウント", "Google account"),
    "bk.folder_mode": ("同期フォルダ", "Sync folder"),
    "bk.login": ("Google でログイン", "Sign in with Google"), "bk.logout": ("ログアウト", "Sign out"),
    "bk.signed_in": ("ログイン中: {email}", "Signed in: {email}"),
    "bk.signed_out": ("ログインしていません。", "Not signed in."),
    "bk.waiting_browser": ("ブラウザで Google にログインしてください…", "Please sign in to Google in your browser..."),
    "bk.google_note": ("保存先は、このアプリ専用の非表示領域です（Google ドライブの他のファイルは見えません）。"
                       "パスワードは Google のページで入力し、このアプリには渡りません。",
                       "Data is saved to a hidden area used only by this app (your other Drive files are not accessible). "
                       "Your password is entered on Google's page and is never given to this app."),
    "bk.no_client": ("Google アカウントでのバックアップは、OAuth を設定すると使えます。config/google_oauth.json に "
                     "client_id と client_secret を設定してください（config/google_oauth.example.json を参照）。"
                     "それまでは同期フォルダをご利用ください。",
                     "Backup with a Google account becomes available once OAuth is configured. Put client_id and "
                     "client_secret in config/google_oauth.json (see config/google_oauth.example.json). "
                     "Until then, use a sync folder."),
    "bk.login_fail": ("ログインに失敗しました: {err}", "Sign-in failed: {err}"),
    "bk.logout_confirm": ("ログアウトして、このアプリの保存済みのログイン情報を削除します。よろしいですか？\n"
                          "（クラウド上のバックアップは残ります）",
                          "Sign out and delete this app's saved sign-in? (Backups in the cloud are kept.)"),
    "bk.enable": ("保存のたびに自動でバックアップする", "Back up automatically whenever data is saved"),
    "bk.not_set": ("（未設定）", "(not set)"), "bk.choose": ("フォルダを選択...", "Choose folder..."),
    "bk.need_setup": ("先にログイン（または同期フォルダの選択）をしてください。",
                      "Please sign in (or choose a sync folder) first."),
    "bk.now": ("今すぐバックアップ", "Back up now"), "bk.restore": ("バックアップから復元...", "Restore from backup..."),
    "bk.pick": ("復元するバックアップを選んでください。", "Choose a backup to restore."),
    "bk.restore_btn": ("復元", "Restore"),
    "bk.last": ("最後のバックアップ: {when}", "Last backup: {when}"),
    "bk.never": ("まだバックアップしていません。", "No backup yet."),
    "bk.no_backups": ("バックアップが見つかりません。", "No backups were found."),
    "bk.done": ("バックアップしました: {when}", "Backed up: {when}"),
    "bk.fail": ("バックアップに失敗しました: {err}", "Backup failed: {err}"),
    "bk.not_ready": ("先にログイン（または同期フォルダの選択）をしてください。",
                     "Please sign in (or choose a sync folder) first."),
    "bk.restore_confirm": ("現在のデータをバックアップの内容（{n} 件）で置き換えます。よろしいですか？\n"
                           "（置き換え前のデータは .bak に残ります）",
                           "Replace the current data with the backup ({n} item(s))?\n"
                           "(The current data is kept as a .bak file.)"),
    "bk.restored": ("{n} 件を復元しました。", "Restored {n} item(s)."),
    "menu.backup": ("クラウドバックアップ...", "Cloud backup..."),
    "set.backup": ("クラウドバックアップ", "Cloud backup"), "set.backup_btn": ("設定...", "Settings..."),
    "menu.view": ("表示", "View"), "menu.columns": ("表示する列", "Columns"),
    "menu.inspector": ("詳細パネル", "Detail panel"), "btn.columns": ("列", "Columns"),
    "insp.empty": ("項目を選択すると、詳細がここに表示されます。", "Select an item to see its details here."),
    "btn.add": ("追加", "Add"), "btn.bulk_add": ("一括追加", "Bulk add"), "btn.bundle_add": ("バンドル追加", "Add bundle"), "btn.edit": ("編集", "Edit"),
    "btn.open_url": ("URLを開く", "Open URL"), "btn.delete": ("削除", "Delete"),
    "count": ("{n} / {total} 件", "{n} / {total} items"),
    "scanning": ("スキャン中…", "Scanning..."),
    "scanned": ("{n} フォルダをスキャン済み", "{n} folder(s) scanned"),
    "delete.title": ("削除確認", "Confirm delete"),
    "delete.msg": ("「{name}」を削除しますか？", "Delete \"{name}\"?"),
    "nourl.title": ("URLなし", "No URL"),
    "nourl.msg": ("この項目にはURLが登録されていません。", "This item has no URL."),
    "err.save": ("保存エラー", "Save error"), "err.generic": ("エラー", "Error"),
    "import.title": ("インポート", "Import"),
    "import.done": ("{n} 件追加しました（重複はスキップ）。", "Added {n} item(s) (duplicates skipped)."),
    "bulk.title": ("一括追加", "Bulk add"),
    "bulk.done": ("{n} 件追加しました（重複 {dup} 件はスキップ）。",
                  "Added {n} item(s) ({dup} duplicate(s) skipped)."),
    # --- Add/edit dialog ---
    "edit.title_edit": ("項目を編集", "Edit item"), "edit.title_add": ("項目を追加", "Add item"),
    "f.name_req": ("名前 *", "Name *"), "f.site_ph": ("例: Plugin Boutique / Splice", "e.g. Plugin Boutique / Splice"),
    "f.date_ph": ("YYYY-MM-DD", "YYYY-MM-DD"),
    "btn.fetch": ("取得", "Fetch"), "btn.save": ("保存", "Save"), "btn.cancel": ("キャンセル", "Cancel"),
    "fetch.enter_url": ("URLを入力してください。", "Please enter a URL."),
    "fetch.running": ("取得中…", "Fetching..."),
    "fetch.fail": ("取得失敗: {err}", "Fetch failed: {err}"),
    "fetch.ok": ("取得しました（空欄のみ反映）", "Fetched (only empty fields were filled)."),
    "fetch.none": ("反映できる情報がないか、既に入力済みです。", "Nothing to fill in, or fields are already filled."),
    "err.input": ("入力エラー", "Input error"),
    "err.name": ("名前は必須です。", "Name is required."),
    "err.date": ("購入日を読み取れません。例: 2026-12-14 / 2026/12/14 / 20261214",
                 "Could not read the purchase date. Examples: 2026-12-14 / 2026/12/14 / 20261214"),
    "btn.today": ("今日", "Today"), "cal.title": ("日付を選択", "Pick a date"),
    "f.date_hint": ("2026-12-14 / 2026/12/14 / 20261214 など", "e.g. 2026-12-14 / 2026/12/14 / 20261214"),
    "err.url": ("URLは http:// または https:// で始めてください。", "The URL must start with http:// or https://."),
    # --- Bulk add dialog ---
    "bd.title": ("管理サイトから一括追加", "Bulk add from a site"),
    "bd.title_bundle": ("バンドルを追加", "Add bundle"),
    "bd.bundle_req": ("バンドル名 *", "Bundle name *"), "bd.bundle_opt": ("バンドル名", "Bundle name"),
    "bd.bundle_ph": ("例: Tonal Balance Control 2 Bundle", "e.g. Tonal Balance Control 2 Bundle"),
    "bd.bundle_ph_opt": ("このバンドルに属する場合（空欄可）", "If these belong to a bundle (optional)"),
    "bd.names_bundle": ("バンドルに含まれる製品（1行に1件）*", "Products in the bundle (one per line) *"),
    "bd.required_bundle": ("バンドル名と製品名は必須です。", "Bundle name and product names are required."),
    "bd.site_opt": ("管理サイト", "Site"),
    "bd.site_req": ("管理サイト *", "Site *"), "bd.site_ph": ("例: iZotope My Products", "e.g. iZotope My Products"),
    "bd.url_ph": ("管理サイトのページURL https://...", "Site page URL https://..."),
    "bd.vendor_ph": ("全件共通（空欄可）", "Shared by all (optional)"),
    "bd.names": ("製品名（1行に1件）*", "Product names (one per line) *"),
    "bd.extract": ("クリップボードのページから抽出", "Extract from clipboard page"),
    "bd.hint": ("管理サイトのページで全選択→コピー後、上のボタンで製品名を抽出できます。"
                "空行は無視。登録済み（名前+メーカーが同じ）はスキップします。",
                "Select all and copy on the site's page, then use the button above to extract product names. "
                "Blank lines are ignored; items already registered (same name + vendor) are skipped."),
    "bd.no_clip": ("クリップボードにテキストがありません。", "The clipboard has no text."),
    "bd.extracted": ("{n} 件を追加しました。不要な行は削除してから「追加」を押してください。",
                     "Added {n} line(s). Remove any you don't need, then press Add."),
    "bd.none_found": ("新しい製品名の候補が見つかりませんでした。", "No new product names were found."),
    "bd.required": ("管理サイトと製品名は必須です。", "Site and product names are required."),
    "extract.title": ("抽出", "Extract"),
    # --- Settings dialog ---
    "set.title": ("設定", "Preferences"), "set.theme": ("テーマ", "Theme"),
    "set.data": ("データフォルダ", "Data folder"), "set.open": ("開く", "Open"),
    "set.scan": ("導入済み判定のスキャン対象フォルダ", "Folders scanned to detect installed items"),
    "set.scan_empty": ("未設定（VST3フォルダやサンプルフォルダを追加）",
                       "None (add your VST3 or sample folders)"),
    "set.add_folder": ("フォルダ追加", "Add folder"), "set.rescan": ("再スキャン", "Rescan"),
    "set.values": ("登録した値（カテゴリ・ジャンル等）", "Registered values (category, genre, etc.)"),
    "set.values_btn": ("管理...", "Manage..."),
    "val.title": ("登録した値の管理", "Manage registered values"),
    "val.intro": ("入力欄の候補になる値を、追加・名前変更・削除できます。",
                  "Add, rename or delete the values offered as suggestions in the input fields."),
    "val.list": ("リスト", "List"), "val.selected": ("選択中の値", "Selected value"),
    "val.name": ("名前", "Name"), "val.count_col": ("件数", "Items"),
    "val.used": ("使用中の項目: {n} 件", "Used by {n} item(s)"),
    "val.defaults": ("初期値を追加", "Add defaults"),
    "val.defaults_done": ("{n} 件の初期値を追加しました。", "Added {n} default value(s)."),
    "val.new": ("新しい値", "New value"),
    "val.hint": ("名前を変えると、その値を使っている項目すべてが更新されます。既にある値と同じ名前にすると統合されます。",
                 "Renaming updates every item that uses the value. Renaming to an existing value merges them."),
    "val.delete_title": ("削除確認", "Confirm delete"),
    "val.delete_used": ("「{name}」を使っている {n} 件の項目の「{field}」を空にします。削除しますか？",
                        "This will clear \"{field}\" on {n} item(s) that use \"{name}\". Delete it?"),
    "set.close": ("閉じる", "Close"),
    # --- Filters ---
    "flt.title": ("フィルタ", "Filter"), "flt.clear": ("すべて解除", "Clear all"), "flt.close": ("閉じる", "Close"),
    "flt.empty": ("(未設定)", "(none)"),
    # --- EULA / Store ---
    "eula.title": ("使用許諾契約", "License Agreement"),
    "eula.note": ("同意しない場合、アプリは終了します。", "If you decline, the app will close."),
    "eula.accept": ("同意する", "I agree"), "eula.decline": ("同意しない", "Decline"),
    "load.err_title": ("読込エラー", "Load error"),
    "load.restore": ("items.json を読めないため .bak から復元します。",
                     "Could not read items.json; restoring from the .bak file."),
    "load.fail": ("items.json を読み込めません。", "Could not read items.json."),
}


def detect_lang() -> str:
    """Pick the initial language from the OS display language (English for anything other than Japanese)"""
    try:
        return "ja" if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0xFF == 0x11 else "en"
    except (AttributeError, OSError):
        return "ja"


def set_lang(lang: str):
    global _lang
    _lang = lang if lang in LANGS else "ja"


def get_lang() -> str:
    return _lang


def t(key: str, **kw) -> str:
    s = _S[key][0 if _lang == "ja" else 1]
    return s.format(**kw) if kw else s


def tv(value: str) -> str:
    """Translation of a stored value for display (free text that is not registered is shown as is)"""
    return VALUES_JA.get(value, value) if _lang == "ja" else value


def to_canon(value: str) -> str:
    """Convert legacy data written in Japanese into the English canonical form"""
    return _JA_TO_CANON.get(value, value)


def disp_list(values: list[str]) -> list[str]:
    return [tv(v) for v in values]


def canon(shown: str, values: list[str]) -> str:
    """Displayed value -> canonical value for saving"""
    return next((v for v in values if tv(v) == shown), to_canon(shown))
