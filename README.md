# mvstmanager

A lightweight Windows app for keeping track of the VST plugins and sample packs you own:
what you bought, where you bought it, and where to download it again.

It is a catalog, not an installer. It does not install plugins, activate licenses or download
large files. Built with Python and tkinter only (no third-party dependencies).

## Features

- Catalog of instruments, effects and samples with vendor, site, bundle, category, music genre,
  acquisition (purchased / limited-time free / free), status (owned / wishlist), purchase date,
  URL and notes
- Search, checkbox filters, sortable and resizable columns, selectable columns, detail panel
- Bulk add from a management site (paste the page text) and bundle add
- Scan the standard VST3 folders to show which products are installed, and register installed plugins
- Import / export JSON and CSV
- Cloud backup to your own Google Drive (app-private folder) or to a sync folder (OneDrive, Dropbox, ...)
- Japanese / English UI, light / dark / system theme
- Update check with a release channel and a beta channel

## Requirements

- Windows
- [uv](https://docs.astral.sh/uv/) (it provides Python 3.14 as needed)

## Run

```
uv run main.py
```

## Where data is stored

- Catalog: `Documents/AudioCatalog/items.json` (daily backups are kept next to it)
- App settings: `config/` in the app folder (not tracked by git)

Serial numbers and passwords are **not** encrypted. If you keep them, put them in the notes field
at your own risk.

## Cloud backup

- **Sync folder**: choose a OneDrive / Dropbox / similar folder; no setup needed.
- **Google Drive**: create an OAuth client of type "Desktop app" in Google Cloud Console, enable the
  Google Drive API, copy `config/google_oauth.example.json` to `config/google_oauth.json` and fill in
  the client ID and secret. The app only requests the `drive.appdata` scope, so it can see its own
  hidden folder and nothing else in your Drive. Only a refresh token is stored locally.

## Updates

Settings > Check for updates. The release channel follows the `release` branch of this repository and
the beta channel follows the `beta` branch. An update replaces only the app code; your data and
`config/` are never touched. Running from a frozen executable cannot self-update.

## Branches

- `develop`: work in progress
- `beta`: beta builds
- `release`: stable builds

## License

[MIT](LICENSE). The in-app license agreement shown on first launch is a separate, provisional text.
