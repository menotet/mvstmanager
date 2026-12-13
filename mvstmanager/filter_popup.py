"""チェックボックス式のフィルタ一覧ポップアップ"""
import customtkinter as ctk

from .constants import ACQUISITIONS, STATUSES, TYPES
from .i18n import t, tv
from .scanner import DL_NO, DL_YES

# key, 見出し (None の values は項目から動的に集める)
SECTIONS = [
    ("type", "種別", TYPES),
    ("category", "カテゴリ", None),
    ("genre", "音楽ジャンル", None),
    ("acquisition", "入手", ACQUISITIONS),
    ("status", "状態", STATUSES),
    ("dl", "導入", [DL_YES, DL_NO]),
    ("vendor", "メーカー", None),
]


class FilterPopup(ctk.CTkToplevel):
    def __init__(self, app, anchor, on_change):
        super().__init__(app)
        self.app, self.on_change = app, on_change
        self.title(t("flt.title"))
        self.transient(app)
        self.resizable(False, False)
        self.bind("<Escape>", lambda e: self.destroy())
        self.vars: dict[tuple[str, str], ctk.BooleanVar] = {}

        body = ctk.CTkScrollableFrame(self, width=260, height=420)
        body.pack(fill="both", expand=True, padx=8, pady=(8, 0))
        for key, label, values in SECTIONS:
            if key == "dl" and app.scan_blob is None:
                continue  # 未スキャン時は導入状態で絞れない
            if values is None:
                values = sorted({i[key] for i in app.store.items}, key=str.lower)
            if not values:
                continue
            ctk.CTkLabel(body, text=t(f"col.{key}"), font=ctk.CTkFont(weight="bold")).pack(anchor="w", pady=(8, 2))
            for v in values:
                var = ctk.BooleanVar(value=v in app.filters[key])
                self.vars[(key, v)] = var
                ctk.CTkCheckBox(body, text=tv(v) or t("flt.empty"), variable=var, checkbox_width=18,
                                checkbox_height=18, command=self.apply).pack(anchor="w", padx=8, pady=2)

        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.pack(fill="x", padx=8, pady=8)
        ctk.CTkButton(bar, text=t("flt.clear"), width=100, fg_color="gray40", hover_color="gray30",
                      command=self.clear).pack(side="left")
        ctk.CTkButton(bar, text=t("flt.close"), width=80, command=self.destroy).pack(side="right")

        # ボタンの真下に表示
        self.update_idletasks()
        self.geometry(f"+{anchor.winfo_rootx()}+{anchor.winfo_rooty() + anchor.winfo_height() + 4}")

    def apply(self):
        for key, _, _ in SECTIONS:
            self.app.filters[key] = {v for (k, v), var in self.vars.items() if k == key and var.get()}
        self.on_change()

    def clear(self):
        for var in self.vars.values():
            var.set(False)
        self.apply()
