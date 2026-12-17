"""Update check and apply dialog"""
import os
import subprocess
import sys
import tkinter as tk
from tkinter import messagebox, ttk

from . import updater
from .constants import CONFIG_DIR, FROZEN, PROJECT_ROOT
from .i18n import t
from .settings import save_settings
from .ui import Choice, Dialog
from .version import DEFAULT_CHANNEL, VERSION


class UpdateDialog(Dialog):
    def __init__(self, app, auto_check: bool = False):
        super().__init__(app, t("up.title"), "520x340")
        self.app = app
        self.remote = None
        ttk.Label(self, text=t("up.current", v=VERSION)).pack(anchor="w", padx=16, pady=(14, 6))

        row = ttk.Frame(self)
        row.pack(anchor="w", padx=16, pady=4)
        ttk.Label(row, text=t("up.channel")).pack(side="left", padx=(0, 10))
        self.names = {t("up.release"): "release", t("up.beta"): "beta"}
        self.channel = Choice(row, list(self.names), command=self._on_channel)
        cur = app.settings.get("update_channel", DEFAULT_CHANNEL)
        self.channel.set(next((k for k, v in self.names.items() if v == cur), t("up.release")))
        self.channel.pack(side="left")
        ttk.Label(self, text=t("up.channel_note"), style="Muted.TLabel", wraplength=480,
                  justify="left").pack(anchor="w", padx=16)

        self.auto = tk.BooleanVar(value=app.settings.get("update_auto", True))
        ttk.Checkbutton(self, text=t("up.auto"), variable=self.auto, command=self._on_auto).pack(
            anchor="w", padx=16, pady=(10, 2))

        self.status = ttk.Label(self, wraplength=480, justify="left")
        self.status.pack(anchor="w", padx=16, pady=(10, 4))
        bar = ttk.Frame(self)
        bar.pack(anchor="w", padx=16, pady=6)
        self.check_btn = ttk.Button(bar, text=t("up.check"), command=self.check)
        self.check_btn.pack(side="left")
        self.apply_btn = ttk.Button(bar, text=t("up.apply"), command=self.apply, state="disabled")
        self.apply_btn.pack(side="left", padx=8)
        ttk.Button(self, text=t("set.close"), command=self.destroy).pack(side="bottom", pady=12)
        if auto_check:
            self.check()

    def _ch(self) -> str:
        return self.names.get(self.channel.get(), DEFAULT_CHANNEL)

    def _on_channel(self, _=None):
        self.app.settings["update_channel"] = self._ch()
        save_settings(self.app.settings)
        self.remote = None
        self.apply_btn.configure(state="disabled")
        self.status.configure(text="")

    def _on_auto(self):
        self.app.settings["update_auto"] = self.auto.get()
        save_settings(self.app.settings)

    def _set(self, text: str):
        if self.winfo_exists():
            self.status.configure(text=text)

    def check(self):
        self.check_btn.configure(state="disabled")
        self._set(t("up.checking"))
        ch = self._ch()
        updater.run_async(lambda: updater.check(ch), self._checked, self)

    def _checked(self, res, err):
        if not self.winfo_exists():
            return
        self.check_btn.configure(state="normal")
        if err:
            self._set(t("up.error", e=err))
            return
        ver, newer = res
        if not newer:
            self._set(t("up.latest", v=ver))
            return
        self.remote = ver
        if updater.can_self_update():
            self._set(t("up.found", v=ver))
            self.apply_btn.configure(state="normal")
        else:
            self._set(t("up.found_manual", v=ver))

    def apply(self):
        if not messagebox.askyesno(t("up.title"), t("up.confirm", v=self.remote), parent=self):
            return
        self.apply_btn.configure(state="disabled")
        self.check_btn.configure(state="disabled")
        self._set(t("up.applying"))
        ch = self._ch()
        backup = CONFIG_DIR / "update_backup"
        updater.run_async(lambda: updater.apply_update(ch, backup), self._applied, self)

    def _applied(self, ver, err):
        if not self.winfo_exists():
            return
        if err:
            self.check_btn.configure(state="normal")
            self._set(t("up.error", e=err))
            return
        messagebox.showinfo(t("up.title"), t("up.done", v=ver), parent=self)
        restart(self.app)


def restart(app):
    """Restart with the updated code"""
    try:
        if FROZEN:
            # A PyInstaller one-file exe passes its state through _PYI*/_MEIPASS2 variables; the new exe must start fresh
            env = {k: v for k, v in os.environ.items() if not k.startswith(("_PYI", "_MEIPASS"))}
            subprocess.Popen([sys.executable], cwd=str(updater.EXE_PATH.parent), env=env)
        else:
            subprocess.Popen([sys.executable, str(PROJECT_ROOT / "main.py")], cwd=str(PROJECT_ROOT),
                             env={k: v for k, v in os.environ.items()})
    except OSError as e:
        messagebox.showerror(t("up.title"), t("up.restart_failed", e=str(e)), parent=app)
        return
    app.destroy()
