"""Pull-down menu bar"""
import tkinter as tk

from .i18n import LANGS, get_lang, t


def build_menubar(app) -> tuple[tk.StringVar, tk.StringVar]:
    """Set the menu bar on app and return the StringVars (for theme, for language)"""
    mb = tk.Menu(app)

    m_file = tk.Menu(mb, tearoff=0)
    m_file.add_command(label=t("menu.import"), command=app.do_import)
    m_file.add_separator()
    m_file.add_command(label=t("menu.export_json"), command=lambda: app.do_export(False))
    m_file.add_command(label=t("menu.export_csv"), command=lambda: app.do_export(True))
    m_file.add_separator()
    m_file.add_command(label=t("menu.scan"), command=app.start_scan)
    m_file.add_command(label=t("menu.from_installed"), command=app.add_from_installed)
    m_file.add_separator()
    m_file.add_command(label=t("menu.backup"), command=app.open_backup)
    m_file.add_separator()
    m_file.add_command(label=t("menu.quit"), command=app.destroy)
    mb.add_cascade(label=t("menu.file"), menu=m_file)

    m_edit = tk.Menu(mb, tearoff=0)
    m_edit.add_command(label=t("menu.add"), command=app.add_item)
    m_edit.add_command(label=t("menu.bulk_add"), command=app.bulk_add)
    m_edit.add_command(label=t("menu.bundle_add"), command=app.bundle_add)
    m_edit.add_command(label=t("menu.edit_item"), command=app.edit_item)
    m_edit.add_command(label=t("menu.open_url"), command=app.open_url)
    m_edit.add_separator()
    m_edit.add_command(label=t("menu.delete"), command=app.delete_item)
    mb.add_cascade(label=t("menu.edit"), menu=m_edit)

    m_view = tk.Menu(mb, tearoff=0)
    m_view.add_command(label=t("menu.columns") + "...", command=app.open_columns)
    m_view.add_checkbutton(label=t("menu.inspector"), variable=app.inspector_var, command=app.toggle_inspector)
    mb.add_cascade(label=t("menu.view"), menu=m_view)

    m_set = tk.Menu(mb, tearoff=0)
    m_theme = tk.Menu(m_set, tearoff=0)
    theme_var = tk.StringVar(value=app.settings.get("theme", "system"))
    for mode in ("system", "light", "dark"):
        m_theme.add_radiobutton(label=t(f"theme.{mode}"), value=mode, variable=theme_var,
                                command=lambda m=mode: app.set_theme(m))
    m_set.add_cascade(label=t("menu.theme"), menu=m_theme)
    m_lang = tk.Menu(m_set, tearoff=0)
    lang_var = tk.StringVar(value=get_lang())
    for code, name in LANGS.items():
        m_lang.add_radiobutton(label=name, value=code, variable=lang_var,
                               command=lambda c=code: app.set_language(c))
    m_set.add_cascade(label=t("menu.language"), menu=m_lang)
    m_set.add_command(label=t("menu.prefs"), command=app.open_settings)
    m_set.add_command(label=t("menu.update"), command=app.open_update)
    mb.add_cascade(label=t("menu.settings"), menu=m_set)

    app.configure(menu=mb)
    return theme_var, lang_var
