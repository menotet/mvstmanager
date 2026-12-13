"""プルダウンメニューバー"""
import tkinter as tk


def build_menubar(app) -> tk.StringVar:
    """app にメニューバーを設定し、テーマ用の StringVar を返す"""
    mb = tk.Menu(app)

    m_file = tk.Menu(mb, tearoff=0)
    m_file.add_command(label="インポート...", command=app.do_import)
    m_file.add_separator()
    m_file.add_command(label="JSON でエクスポート...", command=lambda: app.do_export(False))
    m_file.add_command(label="CSV でエクスポート...", command=lambda: app.do_export(True))
    m_file.add_separator()
    m_file.add_command(label="終了", command=app.destroy)
    mb.add_cascade(label="ファイル(F)", menu=m_file, underline=5)

    m_edit = tk.Menu(mb, tearoff=0)
    m_edit.add_command(label="追加", command=app.add_item)
    m_edit.add_command(label="管理サイトから一括追加...", command=app.bulk_add)
    m_edit.add_command(label="編集", command=app.edit_item)
    m_edit.add_command(label="URLを開く", command=app.open_url)
    m_edit.add_separator()
    m_edit.add_command(label="削除", command=app.delete_item)
    mb.add_cascade(label="編集(E)", menu=m_edit, underline=3)

    m_set = tk.Menu(mb, tearoff=0)
    m_theme = tk.Menu(m_set, tearoff=0)
    theme_var = tk.StringVar(value=app.settings.get("theme", "system"))
    for label, mode in (("システム", "system"), ("ライト", "light"), ("ダーク", "dark")):
        m_theme.add_radiobutton(label=label, value=mode, variable=theme_var,
                                command=lambda m=mode: app.set_theme(m))
    m_set.add_cascade(label="テーマ", menu=m_theme)
    m_set.add_command(label="環境設定...", command=app.open_settings)
    mb.add_cascade(label="設定(S)", menu=m_set, underline=3)

    app.configure(menu=mb)
    return theme_var
