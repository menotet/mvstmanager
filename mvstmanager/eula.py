"""Shows the license agreement and records acceptance (config/eula.json)"""
import json
from tkinter import ttk

from .constants import CONFIG_DIR, EULA_STATE_FILE
from .eula_text import get_eula_text
from .i18n import t
from .ui import Dialog, text_widget


def is_accepted() -> bool:
    try:
        return json.loads(EULA_STATE_FILE.read_text(encoding="utf-8")).get("eula_accepted") is True
    except (OSError, ValueError, AttributeError):
        return False


def save_accepted():
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    EULA_STATE_FILE.write_text(json.dumps({"eula_accepted": True}, indent=2), encoding="utf-8")


def needs_eula() -> bool:
    """Whether acceptance is needed; not needed if eula_accepted in eula.json is true."""
    return not is_accepted()


class EulaDialog(Dialog):
    def __init__(self, master, text: str):
        super().__init__(master, t("eula.title"), "640x560")
        self.accepted = False
        self.protocol("WM_DELETE_WINDOW", self.destroy)  # Closing = not accepted
        wrap = ttk.Frame(self)
        wrap.pack(fill="both", expand=True, padx=16, pady=(16, 8))
        box = text_widget(wrap)
        box.insert("1.0", text)
        box.configure(state="disabled")
        sb = ttk.Scrollbar(wrap, orient="vertical", command=box.yview)
        box.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        box.pack(side="left", fill="both", expand=True)
        ttk.Label(self, text=t("eula.note"), style="Muted.TLabel").pack()
        bar = ttk.Frame(self)
        bar.pack(pady=12)
        ttk.Button(bar, text=t("eula.accept"), command=self._accept).pack(side="left", padx=6)
        ttk.Button(bar, text=t("eula.decline"), command=self.destroy).pack(side="left", padx=6)

    def _accept(self):
        self.accepted = True
        self.destroy()


def ensure_eula_accepted(app) -> bool:
    """Show the dialog if not yet accepted. Returns False if it is not accepted."""
    if not needs_eula():
        return True
    dlg = EulaDialog(app, get_eula_text())
    app.wait_window(dlg)
    if not dlg.accepted:
        return False
    save_accepted()
    return True
