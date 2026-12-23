import tkinter as tk
from tkinter import ttk

PALETTE = {
    "background": "#0b1220",
    "surface": "#111c2f",
    "input": "#0b1628",
    "border": "#25354c",
    "text": "#e6edf7",
    "muted": "#9aabc2",
    "accent": "#38bdf8",
    "accent_hover": "#0ea5e9",
    "accent_text": "#062033",
}


def configure_styles(root: tk.Misc) -> None:
    style = ttk.Style(root)
    style.theme_use("clam" if "clam" in style.theme_names() else "default")
    style.configure(
        ".",
        background=PALETTE["background"],
        foreground=PALETTE["text"],
        font=("Segoe UI", 10),
    )
    style.configure("App.TFrame", background=PALETTE["background"])
    style.configure("TitleBar.TFrame", background=PALETTE["surface"])
    style.configure("CardContent.TFrame", background=PALETTE["surface"])
    style.configure(
        "Card.TFrame",
        background=PALETTE["surface"],
        bordercolor=PALETTE["border"],
        relief="solid",
        borderwidth=1,
    )
    style.configure(
        "Logo.TLabel",
        background=PALETTE["background"],
        padding=0,
    )
    style.configure(
        "TitleBarLogo.TLabel",
        background=PALETTE["surface"],
        padding=0,
    )
    style.configure(
        "Eyebrow.TLabel",
        background=PALETTE["background"],
        foreground=PALETTE["accent"],
        font=("Segoe UI", 9, "bold"),
    )
    style.configure(
        "Title.TLabel",
        background=PALETTE["background"],
        foreground=PALETTE["text"],
        font=("Segoe UI", 23, "bold"),
    )
    style.configure(
        "Subtitle.TLabel",
        background=PALETTE["background"],
        foreground=PALETTE["muted"],
        font=("Segoe UI", 10),
    )
    style.configure(
        "Section.TLabel",
        background=PALETTE["surface"],
        foreground=PALETTE["text"],
        font=("Segoe UI", 12, "bold"),
    )
    style.configure(
        "Field.TLabel",
        background=PALETTE["surface"],
        foreground=PALETTE["muted"],
        font=("Segoe UI", 9, "bold"),
    )
    style.configure(
        "Helper.TLabel",
        background=PALETTE["surface"],
        foreground=PALETTE["muted"],
        font=("Segoe UI", 9),
    )
    style.configure(
        "Status.TLabel",
        background=PALETTE["surface"],
        foreground=PALETTE["muted"],
        font=("Segoe UI", 9),
    )
    style.configure(
        "Privacy.TLabel",
        background=PALETTE["surface"],
        foreground=PALETTE["muted"],
        font=("Segoe UI", 9),
    )
    style.configure(
        "Path.TCombobox",
        fieldbackground=PALETTE["input"],
        background=PALETTE["input"],
        foreground=PALETTE["text"],
        arrowcolor=PALETTE["muted"],
        bordercolor=PALETTE["border"],
        lightcolor=PALETTE["border"],
        darkcolor=PALETTE["border"],
        insertcolor=PALETTE["text"],
        padding=(9, 7),
    )
    style.map(
        "Path.TCombobox",
        fieldbackground=[
            ("readonly", PALETTE["input"]),
            ("disabled", PALETTE["surface"]),
        ],
        foreground=[("disabled", PALETTE["muted"])],
        bordercolor=[("focus", PALETTE["accent"])],
    )
    style.configure(
        "Primary.TButton",
        background=PALETTE["accent"],
        foreground=PALETTE["accent_text"],
        borderwidth=0,
        focuscolor=PALETTE["accent"],
        font=("Segoe UI", 10, "bold"),
        padding=(17, 11),
    )
    style.map(
        "Primary.TButton",
        background=[
            ("disabled", PALETTE["border"]),
            ("pressed", PALETTE["accent_hover"]),
            ("active", PALETTE["accent_hover"]),
        ],
        foreground=[("disabled", PALETTE["muted"])],
    )
    style.configure(
        "Secondary.TButton",
        background=PALETTE["surface"],
        foreground=PALETTE["text"],
        bordercolor=PALETTE["border"],
        focuscolor=PALETTE["accent"],
        padding=(13, 9),
    )
    style.map(
        "Secondary.TButton",
        background=[
            ("disabled", PALETTE["surface"]),
            ("pressed", PALETTE["border"]),
            ("active", PALETTE["border"]),
        ],
        foreground=[("disabled", PALETTE["muted"])],
    )
    style.configure(
        "Horizontal.TProgressbar",
        background=PALETTE["accent"],
        troughcolor=PALETTE["input"],
        bordercolor=PALETTE["input"],
        lightcolor=PALETTE["accent"],
        darkcolor=PALETTE["accent"],
        thickness=8,
    )
