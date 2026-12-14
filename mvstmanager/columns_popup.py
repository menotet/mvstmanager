"""表示する列を選ぶポップアップ (クリックしても閉じず、チェックが常に見える)"""
from tkinter import ttk

from .constants import COLUMNS
from .i18n import t
from .ui import Dialog


class ColumnsPopup(Dialog):
    def __init__(self, app, anchor=None):
        super().__init__(app, t("menu.columns"), "210x" + str(90 + 28 * len(COLUMNS)))
        self.bind("<Escape>", lambda e: self.destroy())
        body = ttk.Frame(self)
        body.pack(fill="both", expand=True, padx=14, pady=(12, 4))
        for key, _ in COLUMNS:
            cb = ttk.Checkbutton(body, text=t(f"col.{key}"),
                                 variable=app.col_vars[key] if key != "name" else None,
                                 command=app.apply_columns)
            if key == "name":
                cb.state(["selected", "disabled"])  # 名前は常に表示
            cb.pack(anchor="w", pady=2)
        ttk.Button(self, text=t("flt.close"), command=self.destroy).pack(pady=(0, 10))
        # ボタンの真下 (メニューから開いた場合はウィンドウの左上付近) に表示
        self.update_idletasks()
        if anchor is not None:
            x, y = anchor.winfo_rootx(), anchor.winfo_rooty() + anchor.winfo_height() + 4
        else:
            x, y = app.winfo_rootx() + 40, app.winfo_rooty() + 40
        self.geometry(f"+{x}+{y}")
