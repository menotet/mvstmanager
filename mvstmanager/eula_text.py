"""Text of the license agreement"""

EULA_TEXT_JA = """\
VST & Sample Manager 使用許諾契約書（仮）

本ソフトウェア「VST & Sample Manager」（以下「本ソフト」）をご利用になる前に、以下の内容をお読みください。「同意する」を選択した場合、本契約に同意したものとみなします。同意いただけない場合は、本ソフトを使用できません。

第1条（目的）
本ソフトは、VSTプラグインおよびオーディオサンプルの所有・購入情報と、ダウンロード元やメーカーのURLを、利用者自身が記録・管理するためのツールです。

第2条（本ソフトが行わないこと）
本ソフトは、プラグインやサンプルのインストール代行、ライセンス認証、ファイルのダウンロードおよび配信を行いません。これらは利用者が各メーカー・販売元の規約に従って自身で行うものとします。

第3条（データの取り扱い）
1. 登録したデータは、利用者のパソコン内（Documents/AudioCatalog）にのみ保存されます（次項のクラウドバックアップを有効にした場合を除く）。開発者を含む第三者へ送信されることはありません。
2. 「URLから取得」機能の使用時に限り、利用者が指定したURLのウェブサイトへアクセスします。
3. シリアル番号・パスワードなどの機密情報は、暗号化して保存されません。登録する場合は、利用者自身の責任でメモ欄に記載してください。
4. クラウドバックアップ機能を使用した場合、データのコピーが、利用者のGoogleアカウント（Google ドライブ内の本ソフト専用領域）または利用者が指定した同期フォルダに保存されます。Googleアカウントでのログインは、Googleのページ上で行われ、パスワードは本ソフトに渡されません。本ソフトが保存するのは、ログイン状態を保つためのトークンのみで、これは利用者のパソコン内に保存されます。クラウド上のデータにはGoogle等の各サービスの規約が適用され、開発者はこれにアクセスしません。ログアウトにより、保存されたトークンは削除されます。
5. 本ソフトはデータのバックアップ機能を備えますが、データの保全を保証するものではありません。重要なデータは、利用者自身でもエクスポート等によりバックアップしてください。

第4条（第三者の権利）
利用者は、登録する情報および本ソフトの利用が、各メーカー・販売元の利用規約および関連法令に違反しないよう、自らの責任で判断するものとします。

第5条（免責）
本ソフトは現状有姿で提供され、動作の正確性、特定目的への適合性、データの消失や破損がないことについて、いかなる保証も行いません。本ソフトの使用または使用不能により生じた損害について、開発者は責任を負いません。

第6条（変更）
本契約の内容は、予告なく変更される場合があります。内容が変更された場合、改めて同意をお願いすることがあります。

※ 本書は仮のものです。公開・配布の前に内容を確認・修正してください。
"""

EULA_TEXT_EN = """\
VST & Sample Manager License Agreement (Draft)

Please read the following before using "VST & Sample Manager" (the "Software"). By selecting "I agree" you accept this agreement. If you do not agree, you may not use the Software.

Article 1 (Purpose)
The Software is a tool for recording and managing, on your own, information about the VST plugins and audio samples you own or have purchased, together with their download and vendor URLs.

Article 2 (What the Software does not do)
The Software does not install plugins or samples on your behalf, activate licenses, or download or distribute files. You are responsible for doing these yourself in accordance with the terms of each vendor or seller.

Article 3 (Handling of data)
1. The data you register is stored only on your own computer (Documents/AudioCatalog), except for cloud backup as described below. It is never sent to the developer or any third party.
2. The Software accesses the website at a URL you specify only when you use the "Fetch from URL" feature.
3. Confidential information such as serial numbers and passwords is not encrypted. If you choose to record such information, enter it in the notes field at your own responsibility.
4. If you use cloud backup, a copy of your data is saved to your Google account (an area of Google Drive dedicated to the Software) or to a sync folder you specify. Sign-in takes place on Google's own page and your password is never given to the Software; the Software stores only a token that keeps you signed in, on your own computer. Data in the cloud is subject to the terms of the service provider (e.g. Google), and the developer has no access to it. Signing out deletes the stored token.
5. The Software provides data backups, but does not guarantee that your data will be preserved. Please also keep your own backups, for example by exporting your data.

Article 4 (Third-party rights)
You are responsible for ensuring that the information you register and your use of the Software comply with the terms of each vendor or seller and with applicable laws.

Article 5 (Disclaimer)
The Software is provided "as is" without warranty of any kind, including accuracy, fitness for a particular purpose, or freedom from data loss or corruption. The developer is not liable for any damages arising from the use of, or inability to use, the Software.

Article 6 (Changes)
This agreement may be changed without notice. If it is changed, you may be asked to agree again.

* This is a draft. Please review and revise it before any public release.
"""


def get_eula_text() -> str:
    from .i18n import get_lang
    return EULA_TEXT_JA if get_lang() == "ja" else EULA_TEXT_EN
