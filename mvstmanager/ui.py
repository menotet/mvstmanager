"""標準 tkinter/ttk だけで作る軽量UIの共通部品 (テーマ・ダイアログ・選択ボタン等)"""
import calendar
import re
import tkinter as tk
from datetime import date, datetime
from tkinter import ttk

from .i18n import get_lang, t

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
    for w in ("TCheckbutton", "TRadiobutton"):  # チェック/選択の印は常に見えるよう、背景と印の色を明示
        s.configure(w, background=p["bg"], foreground=p["fg"], indicatorbackground=p["field"],
                    indicatorforeground=p["fg"], indicatorcolor=p["field"])
        s.map(w, indicatorcolor=[("selected", p["sel"]), ("!selected", p["field"])],
              indicatorforeground=[("selected", "#ffffff"), ("!selected", p["fg"])])
    s.map("TCheckbutton", background=[("active", p["bg"])])
    s.map("TRadiobutton", background=[("active", p["bg"])])
    s.configure("Treeview", background=p["field"], fieldbackground=p["field"], foreground=p["fg"],
                rowheight=26, borderwidth=0)
    s.map("Treeview", background=[("selected", p["sel"])], foreground=[("selected", "#ffffff")])
    # 見出しにも枠線を付け、列の区切りを見分けやすくする
    s.configure("Treeview.Heading", background=p["head"], foreground=p["fg"], relief="solid", borderwidth=1,
                bordercolor=p["border"], lightcolor=p["head"], darkcolor=p["head"], padding=(6, 3))
    s.map("Treeview.Heading", background=[("active", p["head"])])
    # つまみが溝と見分けられるよう、つまみは濃い色・溝は薄い色にする
    s.configure("TScrollbar", background=p["border"], troughcolor=p["head"], bordercolor=p["head"],
                arrowcolor=p["fg"], gripcount=0)
    s.map("TScrollbar", background=[("active", p["muted"]), ("pressed", p["muted"])])
    root.configure(bg=p["bg"])
    root.option_add("*Font", FONT)
    for w, opts in (("Menu", dict(background=p["field"], foreground=p["fg"], activeBackground=p["sel"],
                                  activeForeground="#ffffff")),):
        for k, v in opts.items():
            root.option_add(f"*{w}.{k}", v)
    root.option_add("*Menu.relief", "flat")
    # チェック/ラジオの印がマウスオーバーしなくても見えるよう、背景と区別できる色にする
    root.option_add("*Menu.selectColor", p["fg"])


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


def parse_date(text: str) -> str | None:
    """ゆるい日付入力を YYYY-MM-DD に直す。空文字は "" 、解釈できなければ None。
    対応例: 2026-12-14 / 2026/12/14 / 2026.12.14 / 20261214 / 2026年12月14日 / 12/14 (今年)"""
    s = text.strip().translate(str.maketrans("０１２３４５６７８９－／．", "0123456789-/."))
    if not s:
        return ""
    s = s.replace("年", "-").replace("月", "-").replace("日", "")
    nums = re.findall(r"\d+", s)
    try:
        if len(nums) == 1 and len(nums[0]) == 8:
            y, m, d = int(nums[0][:4]), int(nums[0][4:6]), int(nums[0][6:])
        elif len(nums) == 3 and len(nums[0]) == 4:
            y, m, d = map(int, nums)
        elif len(nums) == 2:  # 月/日 → 今年
            y, (m, d) = date.today().year, map(int, nums)
        else:
            return None
        return date(y, m, d).isoformat()
    except ValueError:
        return None


class DateField(ttk.Frame):
    """日付入力: ゆるい書式で入力 + 「今日」ボタン + カレンダー選択"""

    def __init__(self, parent, value: str = ""):
        super().__init__(parent)
        self.var = tk.StringVar(value=value)
        self.entry = ttk.Entry(self, textvariable=self.var, width=14)
        self.entry.pack(side="left")
        ttk.Button(self, text="\U0001F4C5", width=3, command=self.open_calendar).pack(side="left", padx=(4, 0))
        ttk.Button(self, text=t("btn.today"), command=lambda: self.var.set(date.today().isoformat())).pack(
            side="left", padx=(4, 0))
        ttk.Button(self, text="✕", width=3, command=lambda: self.var.set("")).pack(side="left", padx=(4, 0))
        self.entry.bind("<FocusOut>", lambda e: self._normalize())

    def _normalize(self):
        d = parse_date(self.var.get())
        if d is not None:
            self.var.set(d)

    def value(self) -> str | None:
        """正規化した日付。空なら ""、解釈できなければ None"""
        return parse_date(self.var.get())

    def open_calendar(self):
        CalendarPopup(self.winfo_toplevel(), self, parse_date(self.var.get()) or date.today().isoformat())


class CalendarPopup(Dialog):
    def __init__(self, master, field: DateField, current: str):
        super().__init__(master, t("cal.title"), "260x250")
        self.field = field
        cur = datetime.strptime(current, "%Y-%m-%d").date()
        self.year, self.month, self.selected = cur.year, cur.month, cur
        self.bind("<Escape>", lambda e: self.destroy())
        head = ttk.Frame(self)
        head.pack(fill="x", padx=8, pady=(8, 4))
        ttk.Button(head, text="◀", width=3, command=lambda: self.shift(-1)).pack(side="left")
        ttk.Button(head, text="▶", width=3, command=lambda: self.shift(1)).pack(side="right")
        self.title_lbl = ttk.Label(head, anchor="center")
        self.title_lbl.pack(fill="x", expand=True)
        self.grid_frame = ttk.Frame(self)
        self.grid_frame.pack(padx=8, pady=4)
        self.render()
        x, y = field.winfo_rootx(), field.winfo_rooty() + field.winfo_height() + 4
        self.geometry(f"+{x}+{y}")

    def shift(self, delta: int):
        m = self.month - 1 + delta
        self.year, self.month = self.year + m // 12, m % 12 + 1
        self.render()

    def render(self):
        for w in self.grid_frame.winfo_children():
            w.destroy()
        ja = get_lang() == "ja"
        self.title_lbl.configure(text=f"{self.year}年{self.month}月" if ja else f"{calendar.month_name[self.month]} {self.year}")
        for c, name in enumerate("日月火水木金土" if ja else ["Su", "Mo", "Tu", "We", "Th", "Fr", "Sa"]):
            ttk.Label(self.grid_frame, text=name, width=4, anchor="center", style="Muted.TLabel").grid(row=0, column=c)
        today = date.today()
        for r, week in enumerate(calendar.Calendar(firstweekday=6).monthdayscalendar(self.year, self.month), 1):
            for c, day in enumerate(week):
                if not day:
                    continue
                d = date(self.year, self.month, day)
                style = "Danger.TButton" if d == self.selected else "TButton"
                ttk.Button(self.grid_frame, text=("·" if d == today else "") + str(day), width=3, style=style,
                           command=lambda d=d: self.pick(d)).grid(row=r, column=c, padx=1, pady=1)

    def pick(self, d: date):
        self.field.var.set(d.isoformat())
        self.destroy()
