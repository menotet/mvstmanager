"""Cloud backup settings, manual run and restore (Google account / sync folder)"""
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from . import google_drive as gd
from .cloud_backup import GOOGLE_ENABLED, backup_dir, backup_ready, detect_sync_folders, list_entries, mode
from .i18n import t
from .settings import save_settings
from .ui import Choice, Dialog


class BackupDialog(Dialog):
    def __init__(self, app):
        super().__init__(app, t("bk.title"), "600x600")
        self.app = app
        ttk.Label(self, text=t("bk.intro"), wraplength=560, justify="left").pack(anchor="w", padx=16, pady=(14, 6))

        top = ttk.Frame(self)
        top.pack(anchor="w", padx=16, pady=(6, 0))
        ttk.Label(top, text=t("bk.method")).pack(side="left", padx=(0, 10))
        self.names = {t("bk.google"): "google", t("bk.folder_mode"): "folder"}
        self.method = Choice(top, list(self.names), command=self._on_method)
        self.method.set(next(k for k, v in self.names.items() if v == mode(app.settings)))
        self.method.pack(side="left")
        if not GOOGLE_ENABLED:  # Gray out the Google option
            for rb in self.method.winfo_children():
                if rb.cget("text") == t("bk.google"):
                    rb.configure(state="disabled")

        # --- Google account ---
        self.g_box = ttk.LabelFrame(self, text=t("bk.google"))
        self.g_box.pack(fill="x", padx=16, pady=8)
        self.g_status = ttk.Label(self.g_box, wraplength=540, justify="left")
        self.g_status.pack(anchor="w", padx=10, pady=(8, 2))
        row = ttk.Frame(self.g_box)
        row.pack(anchor="w", padx=10, pady=(0, 8))
        self.login_btn = ttk.Button(row, text=t("bk.login"), command=self.login)
        self.login_btn.pack(side="left")
        self.logout_btn = ttk.Button(row, text=t("bk.logout"), command=self.logout)
        self.logout_btn.pack(side="left", padx=8)
        self.g_note = ttk.Label(self.g_box, style="Muted.TLabel", wraplength=540, justify="left")
        self.g_note.pack(anchor="w", padx=10, pady=(0, 8))

        # --- Sync folder ---
        self.f_box = ttk.LabelFrame(self, text=t("bk.folder_mode"))
        self.f_box.pack(fill="x", padx=16, pady=4)
        self.folder_lbl = ttk.Label(self.f_box, style="Muted.TLabel", wraplength=540, justify="left")
        self.folder_lbl.pack(anchor="w", padx=10, pady=(8, 2))
        frow = ttk.Frame(self.f_box)
        frow.pack(anchor="w", padx=10, pady=(0, 8))
        ttk.Button(frow, text=t("bk.choose"), command=self.choose).pack(side="left")
        for name, path in detect_sync_folders():
            ttk.Button(frow, text=name, command=lambda p=path: self.set_folder(p)).pack(side="left", padx=(6, 0))

        self.enabled = tk.BooleanVar(value=app.settings.get("backup_enabled", False))
        ttk.Checkbutton(self, text=t("bk.enable"), variable=self.enabled, command=self._on_enable).pack(
            anchor="w", padx=16, pady=(10, 2))
        self.status = ttk.Label(self, style="Muted.TLabel", wraplength=560, justify="left")
        self.status.pack(anchor="w", padx=16, pady=(4, 0))
        bar = ttk.Frame(self)
        bar.pack(anchor="w", padx=16, pady=10)
        ttk.Button(bar, text=t("bk.now"), command=self.now).pack(side="left")
        ttk.Button(bar, text=t("bk.restore"), command=self.restore).pack(side="left", padx=8)
        ttk.Button(self, text=t("set.close"), command=self.destroy).pack(pady=(4, 12))
        self.refresh()

    # ---- Display ----
    def refresh(self):
        s = self.app.settings
        d = backup_dir(s)
        self.folder_lbl.configure(text=str(d) if d else t("bk.not_set"))
        email = gd.account_email()
        self.g_status.configure(text=t("bk.signed_in", email=email) if email else t("bk.signed_out"))
        self.login_btn.configure(state="disabled" if email or not gd.is_configured() else "normal")
        self.logout_btn.configure(state="normal" if email else "disabled")
        self.g_note.configure(text=t("bk.google_soon") if not GOOGLE_ENABLED else
                              t("bk.google_note") if gd.is_configured() else t("bk.no_client"))
        last = s.get("last_backup", "")
        self.status.configure(text=t("bk.last", when=last) if last else t("bk.never"))
        is_google = mode(s) == "google"
        for box, on in ((self.g_box, is_google), (self.f_box, not is_google)):
            for w in self._descendants(box):
                try:
                    w.configure(state="normal" if on and w not in (self.login_btn, self.logout_btn) else "disabled")
                except tk.TclError:
                    pass
        if is_google:  # Re-apply enabled/disabled states of login/logout for the current state
            self.login_btn.configure(state="disabled" if email or not gd.is_configured() else "normal")
            self.logout_btn.configure(state="normal" if email else "disabled")

    @staticmethod
    def _descendants(w):
        for c in w.winfo_children():
            yield c
            yield from BackupDialog._descendants(c)

    # ---- Actions ----
    def _on_method(self, shown):
        self.app.settings["backup_mode"] = self.names[shown]
        save_settings(self.app.settings)
        if self.enabled.get() and not backup_ready(self.app.settings):
            self.enabled.set(False)
            self.app.settings["backup_enabled"] = False
            save_settings(self.app.settings)
        self.refresh()

    def _on_enable(self):
        if self.enabled.get() and not backup_ready(self.app.settings):
            messagebox.showinfo(t("bk.title"), t("bk.need_setup"), parent=self)
            self.enabled.set(False)
            return
        self.app.settings["backup_enabled"] = self.enabled.get()
        save_settings(self.app.settings)

    def login(self):
        self.login_btn.configure(state="disabled")
        self.g_status.configure(text=t("bk.waiting_browser"))

        def done(email, err):
            if not self.winfo_exists():
                return
            if err:
                messagebox.showerror(t("bk.title"), t("bk.login_fail", err=err), parent=self)
            self.refresh()
        gd.login_async(self, done)

    def logout(self):
        if not messagebox.askyesno(t("bk.title"), t("bk.logout_confirm"), parent=self):
            return
        gd.logout()
        self.app.settings["backup_enabled"] = False if mode(self.app.settings) == "google" else \
            self.app.settings.get("backup_enabled", False)
        self.enabled.set(self.app.settings["backup_enabled"])
        save_settings(self.app.settings)
        self.refresh()

    def set_folder(self, path: str):
        self.app.settings["backup_dir"] = path
        save_settings(self.app.settings)
        self.refresh()

    def choose(self):
        d = filedialog.askdirectory(parent=self)
        if d:
            self.set_folder(d)

    def now(self):
        self.app.run_backup(manual=True, on_done=lambda ok, err: self.winfo_exists() and self.refresh())

    def restore(self):
        if not backup_ready(self.app.settings):
            messagebox.showinfo(t("bk.title"), t("bk.not_ready"), parent=self)
            return
        self.configure(cursor="watch")
        self.update_idletasks()
        try:
            entries = list_entries(self.app.settings)
        except (OSError, gd.GoogleError) as e:
            messagebox.showerror(t("bk.title"), str(e), parent=self)
            return
        finally:
            self.configure(cursor="")
        if not entries:
            messagebox.showinfo(t("bk.title"), t("bk.no_backups"), parent=self)
            return
        PickDialog(self, entries, lambda e: self.app.restore_backup(e.read, parent=self) and self.refresh())


class PickDialog(Dialog):
    """Pick the backup to restore from a list"""

    def __init__(self, master, entries, on_pick):
        super().__init__(master, t("bk.restore"), "460x340")
        self.entries, self.on_pick = entries, on_pick
        ttk.Label(self, text=t("bk.pick")).pack(anchor="w", padx=12, pady=(10, 4))
        box = ttk.Frame(self)
        box.pack(fill="both", expand=True, padx=12)
        self.lb = tk.Listbox(box, activestyle="none", exportselection=False)
        sb = ttk.Scrollbar(box, orient="vertical", command=self.lb.yview)
        self.lb.configure(yscrollcommand=sb.set)
        self.lb.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        for e in entries:
            self.lb.insert("end", e.label)
        self.lb.selection_set(0)
        self.lb.bind("<Double-1>", lambda e: self.pick())
        bar = ttk.Frame(self)
        bar.pack(pady=10)
        ttk.Button(bar, text=t("bk.restore_btn"), command=self.pick).pack(side="left", padx=6)
        ttk.Button(bar, text=t("btn.cancel"), command=self.destroy).pack(side="left", padx=6)

    def pick(self):
        sel = self.lb.curselection()
        if not sel:
            return
        entry = self.entries[sel[0]]
        self.destroy()
        self.on_pick(entry)
