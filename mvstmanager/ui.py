"""標準 tkinter/ttk だけで作る軽量UIの共通部品 (テーマ・ダイアログ・選択ボタン等)"""
import tkinter as tk
from tkinter import ttk

FONT = ("Yu Gothic UI", 10)

PALETTES = {
    "light": dict(bg="#f3f3f3", fg="#1a1a1a", field="#ffffff", sel="#3b8ed0", head="#e5e5e5",
                  muted="#777777", border="#c8c8c8", btn="#e1e1e1", btn_active="#d0d0d0"),
    "dark": dict(bg="#2b2b2b", fg="#e6e6e6", field="#1e1e1e", sel="#1f6aa5", head="#3a3a3a",
                 muted="#9a9a9a", border="#555555", btn="#3c3c3c", btn_active="#4a4a4a"),
}
_pal = PALETTES["light"]


def palette() -> dict:
    return _pal


def system_mode() -> str:
    """Windows の「アプリのモード」から light / dark を判定"""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
            return "light" if winreg.QueryValueEx(k, "AppsUseLightTheme")[0] else "dark"
    except (ImportError, OSError):
        return "light"


def apply_theme(root: tk.Misc, mode: str):
    """mode: system / light / dark。ttk のスタイルと tk 標準部品の既定色を設定する"""
    global _pal
    _pal = PALETTES[system_mode() if mode == "system" else mode]
    p = _pal
    s = ttk.Style(root)
    s.theme_use("clam")
    s.configure(".", background=p["bg"], foreground=p["fg"], font=FONT, bordercolor=p["border"],
                lightcolor=p["bg"], darkcolor=p["bg"], troughcolor=p["head"], focuscolor=p["bg"])
    s.configure("TLabel", background=p["bg"], foreground=p["fg"])
    s.configure("Muted.TLabel", foreground=p["muted"])
    s.configure("TButton", background=p["btn"], foreground=p["fg"], padding=(10, 4), borderwidth=1)
    s.map("TButton", background=[("active", p["btn_active"]), ("disabled", p["bg"])],
          foreground=[("disabled", p["muted"])])
    s.configure("Danger.TButton", background="#c0392b", foreground="#ffffff")
    s.map("Danger.TButton", background=[("active", "#962d22")])
    s.configure("TEntry", fieldbackground=p["field"], foreground=p["fg"], insertcolor=p["fg"])
    s.configure("TCombobox", fieldbackground=p["field"], background=p["btn"], foreground=p["fg"],
                arrowcolor=p["fg"], insertcolor=p["fg"])
    s.map("TCombobox", fieldbackground=[("readonly", p["field"])], foreground=[("readonly", p["fg"])])
    s.configure("TCheckbutton", background=p["bg"], foreground=p["fg"])
    s.configure("TRadiobutton", background=p["bg"], foreground=p["fg"])
    s.map("TCheckbutton", background=[("active", p["bg"])])
    s.map("TRadiobutton", background=[("active", p["bg"])])
    s.configure("Treeview", background=p["field"], fieldbackground=p["field"], foreground=p["fg"],
                rowheight=26, borderwidth=0)
    s.map("Treeview", background=[("selected", p["sel"])], foreground=[("selected", "#ffffff")])
    s.configure("Treeview.Heading", background=p["head"], foreground=p["fg"], relief="flat")
    s.map("Treeview.Heading", background=[("active", p["head"])])
    s.configure("TScrollbar", background=p["btn"], arrowcolor=p["fg"])
    root.configure(bg=p["bg"])
    root.option_add("*Font", FONT)
    for w, opts in (("Menu", dict(background=p["field"], foreground=p["fg"], activeBackground=p["sel"],
                                  activeForeground="#ffffff")),):
        for k, v in opts.items():
            root.option_add(f"*{w}.{k}", v)
    root.option_add("*Menu.relief", "flat")


def text_widget(parent, **kw) -> tk.Text:
    p = _pal
    return tk.Text(parent, bg=p["field"], fg=p["fg"], insertbackground=p["fg"], relief="flat",
                   highlightthickness=1, highlightbackground=p["border"], highlightcolor=p["sel"],
                   wrap="word", font=FONT, **kw)


class Dialog(tk.Toplevel):
    """モーダルな子ウィンドウの共通土台"""

    def __init__(self, master, title: str, size: str, resizable: bool = False):
        super().__init__(master, bg=_pal["bg"])
        self.title(title)
        self.geometry(size)
        self.resizable(resizable, resizable)
        self.transient(master)
        self.after(50, self._grab)

    def _grab(self):
        try:
            self.grab_set()
        except tk.TclError:
            pass  # 既に閉じられた


class Choice(ttk.Frame):
    """横並びのラジオボタンによる単一選択 (get/set)"""

    def __init__(self, parent, values: list[str], command=None):
        super().__init__(parent)
        self.var = tk.StringVar(value=values[0] if values else "")
        for v in values:
            ttk.Radiobutton(self, text=v, value=v, variable=self.var,
                            command=(lambda: command(self.var.get())) if command else None
                            ).pack(side="left", padx=(0, 12))

    def get(self) -> str:
        return self.var.get()

    def set(self, v: str):
        self.var.set(v)


class ScrollFrame(ttk.Frame):
    """縦スクロールできる領域。中身は .body に配置する"""

    def __init__(self, parent, width=260, height=300):
        super().__init__(parent)
        self.canvas = tk.Canvas(self, width=width, height=height, highlightthickness=0, bg=_pal["bg"])
        sb = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.body = ttk.Frame(self.canvas)
        win = self.canvas.create_window((0, 0), window=self.body, anchor="nw")
        self.body.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(win, width=e.width))
        self.canvas.bind("<Enter>", lambda e: self.canvas.bind_all("<MouseWheel>", self._wheel))
        self.canvas.bind("<Leave>", lambda e: self.canvas.unbind_all("<MouseWheel>"))

    def _wheel(self, e):
        self.canvas.yview_scroll(-1 * (e.delta // 120), "units")
