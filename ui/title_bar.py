from collections.abc import Callable
import tkinter as tk
from tkinter import ttk
from typing import Optional

from ui.theme import PALETTE


class CustomTitleBar(ttk.Frame):
    def __init__(
        self,
        parent: tk.Misc,
        *,
        logo: Optional[tk.PhotoImage],
        on_drag: Callable[[tk.Event], None],
        on_minimize: Callable[[], None],
        on_toggle_maximize: Callable[[], None],
        on_titlebar_double_click: Callable[[tk.Event], None],
        on_close: Callable[[], None],
    ) -> None:
        super().__init__(parent, style="TitleBar.TFrame")
        self._title_icon: Optional[tk.PhotoImage] = None
        title_bar = ttk.Frame(
            self,
            style="TitleBar.TFrame",
            padding=(10, 0, 0, 0),
        )
        title_bar.pack(fill="x")
        title_bar.pack_propagate(False)
        title_bar.configure(height=38)

        if logo is not None:
            self._title_icon = logo.subsample(2, 2)
            icon = ttk.Label(
                title_bar,
                image=self._title_icon,
                style="TitleBarLogo.TLabel",
            )
            icon.pack(side="left", padx=(0, 8))
            self._bind_drag(icon, on_drag, on_titlebar_double_click)

        title = ttk.Label(
            title_bar,
            text="Repo Dumper",
            background=PALETTE["surface"],
            foreground=PALETTE["text"],
            font=("Segoe UI", 9, "bold"),
        )
        title.pack(side="left", fill="y")
        self._bind_drag(title, on_drag, on_titlebar_double_click)
        self._bind_drag(title_bar, on_drag, on_titlebar_double_click)

        controls = ttk.Frame(title_bar, style="TitleBar.TFrame")
        controls.pack(side="right", fill="y")
        self._create_window_control(
            controls,
            text="—",
            command=on_minimize,
            label="Minimize",
        )
        self.maximize_button = self._create_window_control(
            controls,
            text="□",
            command=on_toggle_maximize,
            label="Maximize",
        )
        self._create_window_control(
            controls,
            text="×",
            command=on_close,
            label="Close",
            close=True,
        )

        tk.Frame(
            self,
            background=PALETTE["border"],
            height=1,
        ).pack(fill="x")

    def set_maximized(self, maximized: bool) -> None:
        self.maximize_button.configure(text="❐" if maximized else "□")

    @staticmethod
    def _bind_drag(
        widget: tk.Widget,
        on_drag: Callable[[tk.Event], None],
        on_titlebar_double_click: Callable[[tk.Event], None],
    ) -> None:
        widget.bind("<ButtonPress-1>", on_drag)
        widget.bind("<Double-Button-1>", on_titlebar_double_click)

    @staticmethod
    def _create_window_control(
        parent: ttk.Frame,
        *,
        text: str,
        command: Callable[[], None],
        label: str,
        close: bool = False,
    ) -> tk.Button:
        background = PALETTE["surface"]
        hover_background = "#c42b1c" if close else PALETTE["border"]
        foreground = PALETTE["text"] if close else PALETTE["muted"]
        button = tk.Button(
            parent,
            name=label.lower(),
            text=text,
            command=command,
            background=background,
            foreground=foreground,
            activebackground=hover_background,
            activeforeground=PALETTE["text"],
            relief="flat",
            borderwidth=0,
            highlightthickness=0,
            font=("Segoe UI Symbol", 11),
            width=5,
            takefocus=False,
            cursor="hand2",
        )
        button.pack(side="left", fill="y")
        button.bind(
            "<Enter>",
            lambda event: event.widget.configure(background=hover_background),
        )
        button.bind(
            "<Leave>",
            lambda event: event.widget.configure(background=background),
        )
        return button
