# mvstmanager

所有している VST プラグインやサンプルを管理する、Windows 向けの軽量アプリです。
何を買ったか、どこで買ったか、どこから再ダウンロードできるかを記録します。

管理用のカタログであり、インストーラーではありません。プラグインのインストール、
ライセンス認証、大きなファイルのダウンロードは行いません。
Python と tkinter だけで作られており、外部ライブラリには依存しません。

![メイン画面](docs/images/main.png)

## 主な機能

- 音源・エフェクト・サンプルの一覧管理(メーカー、サイト、バンドル、カテゴリ、音楽ジャンル、
  入手方法(購入 / 期間限定無料 / 無料)、状態(所有 / ほしい物)、購入日、URL、メモ)
- 検索、チェックボックスによるフィルタ、並べ替え、列幅の変更、表示する列の選択、詳細パネル
- 管理サイトのページ内容を貼り付けて製品を一括追加、バンドルでの追加
- 標準の VST3 フォルダをスキャンして導入済みかを表示、導入済みのプラグインから登録
- JSON / CSV のインポート・エクスポート
- クラウドバックアップ: 自分の Google ドライブ(アプリ専用領域)または同期フォルダ(OneDrive、Dropbox など)
- 日本語 / English の切り替え、ライト / ダーク / システムのテーマ
- リリース版とベータ版のチャンネルを選べるアップデート機能

## 画面

項目の追加・編集は、次のダイアログで行います。

<img src="docs/images/edit.png" alt="項目の編集ダイアログ" width="360">

(画像は架空のデータです。`uv run --with pillow python tools/screenshots.py` で撮り直せます。)

## インストール

[Releases](../../releases) から最新の `mvstmanager.exe` をダウンロードして、好きなフォルダに置いて起動します。
インストーラーはありません。

- コード署名をしていないため、初回は Windows の SmartScreen が警告を出すことがあります。
  「詳細情報」から「実行」を選んでください。リリースに添付した `mvstmanager.exe.sha256` で、
  ダウンロードしたファイルが一致することを確認できます。
- ベータ版(`-beta` の付いたバージョン)は「Pre-release」として公開されます。
- 自動更新を使うため、exe は書き込みできるフォルダ(例: ドキュメントやデスクトップ)に置いてください。

## ソースから実行

必要なもの: Windows と [uv](https://docs.astral.sh/uv/)(Python 3.14 も uv が用意します)。

```
uv run main.py
```

## データの保存場所

- 一覧データ: `Documents/AudioCatalog/items.json`(同じ場所に日次バックアップも保存)
- アプリの設定:
  - exe 版: `%LOCALAPPDATA%\mvstmanager\config`
  - ソース版: アプリのフォルダ内の `config/`(git の管理対象外)

シリアル番号やパスワードは暗号化されません。保存する場合はメモ欄に、自己責任で記録してください。

## クラウドバックアップ

- **同期フォルダ**: OneDrive や Dropbox などのフォルダを選ぶだけで使えます。設定は不要です。
- **Google ドライブ**: OAuth を設定すると使えるようになります(未設定の間は選択肢がグレーアウトされ、
  同期フォルダだけが使えます)。設定手順: Google Cloud Console で種類「デスクトップ アプリ」の OAuth クライアントを作成し、
  Google Drive API を有効にします。`config/google_oauth.example.json` を `config/google_oauth.json` に
  コピーして、クライアント ID とシークレットを入力してください(exe 版は設定フォルダに置きます)。
  要求するスコープは `drive.appdata` だけなので、アプリ専用の隠し領域以外のファイルは見えません。
  ローカルに保存するのは更新トークンだけです。

## アップデート

「設定」メニューの「アップデートの確認...」から行います。起動時に自動で確認する設定もあります。
更新されるのはアプリ本体だけで、データと設定には触れません。

- **更新チャンネル**: 「リリース版」は正式リリースだけ、「ベータ版」はプレリリースも対象にします。
- **exe 版**: GitHub の Releases から `mvstmanager.exe` を取得し、チェックサムを確認してから入れ替えて、
  自動で再起動します。
- **ソース版**: リリース版は `release` ブランチ、ベータ版は `beta` ブランチのコードに置き換えます。

## 開発とリリース

ブランチ:

- `develop`: 開発用
- `beta`: ベータ版
- `release`: 安定版

exe のビルド(手元で試す場合):

```
uv run --with pyinstaller python build.py
```

`dist/mvstmanager.exe` が作られます。`config/google_oauth.json` があると exe に同梱され、利用者が
Google の OAuth クライアントを用意しなくても Google ドライブ連携が使えます(このファイルは git に入りません)。

リリースの手順:

1. `mvstmanager/version.py` の `VERSION` を上げてコミットし、`beta` か `release` に反映します。
2. 同じ版のタグを push します。例: `git tag v0.1.1` のあと `git push origin v0.1.1`
   (ベータ版は `v0.2.0-beta.1` のように `-` を含めます)。
3. GitHub Actions(`.github/workflows/release.yml`)が exe をビルドし、`mvstmanager.exe` と
   `mvstmanager.exe.sha256` を添付した Release を作ります。`-` を含むタグはプレリリースになります。

exe に Google のクライアントを同梱する場合は、リポジトリの Secret `GOOGLE_OAUTH_JSON` に
`config/google_oauth.json` の中身を登録します。

## ライセンス

[MIT](LICENSE)。初回起動時に表示されるアプリ内の使用許諾は別のもので、現在は暫定版です。
