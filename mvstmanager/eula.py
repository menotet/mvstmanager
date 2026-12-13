"""使用許諾契約の表示と同意の記録(config/eula.json)"""
import json

import customtkinter as ctk

from .constants import CONFIG_DIR, EULA_STATE_FILE
from .eula_text import get_eula_text
from .i18n import t


def is_accepted() -> bool:
    try:
        return json.loads(EULA_STATE_FILE.read_text(encoding="utf-8")).get("eula_accepted") is True
    except (OSError, ValueError, AttributeError):
        return False


def save_accepted():
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    EULA_STATE_FILE.write_text(json.dumps({"eula_accepted": True}, indent=2), encoding="utf-8")


def needs_eula() -> bool:
    """同意が必要か。eula.json の eula_accepted が true なら不要。"""
    return not is_accepted()


class EulaDialog(ctk.CTkToplevel):
    def __init__(self, master, text: str):
        super().__init__(master)
        self.accepted = False
        self.title(t("eula.title"))
        self.geometry("620x560")
        self.resizable(False, False)
        self.transient(master)
        self.protocol("WM_DELETE_WINDOW", self.destroy)  # 閉じる = 同意しない
        box = ctk.CTkTextbox(self, wrap="word")
        box.insert("1.0", text)
        box.configure(state="disabled")
        box.pack(fill="both", expand=True, padx=16, pady=(16, 8))
        ctk.CTkLabel(self, text=t("eula.note"), text_color="gray").pack()
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.pack(pady=12)
        ctk.CTkButton(bar, text=t("eula.accept"), width=120, command=self._accept).pack(side="left", padx=6)
        ctk.CTkButton(bar, text=t("eula.decline"), width=120, fg_color="gray40", hover_color="gray30",
                      command=self.destroy).pack(side="left", padx=6)
        self.after(100, self.grab_set)

    def _accept(self):
        self.accepted = True
        self.destroy()


def ensure_eula_accepted(app) -> bool:
    """未同意ならダイアログを表示。同意されなければ False。"""
    if not needs_eula():
        return True
    dlg = EulaDialog(app, get_eula_text())
    app.wait_window(dlg)
    if not dlg.accepted:
        return False
    save_accepted()
    return True
