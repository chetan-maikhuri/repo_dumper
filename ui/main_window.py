import ctypes
import logging
import os
import queue
import sys
import threading
import time
import tkinter as tk
from collections.abc import Callable
from concurrent.futures import CancelledError
from tkinter import filedialog, messagebox, ttk

from core.scanner import scan_repository
from core.writer import write_output_file
from utils.recent_paths import RecentPathsStore

logger = logging.getLogger(__name__)

_GWL_STYLE = -16
_WS_CAPTION = 0x00C00000
_WS_THICKFRAME = 0x00040000
_WS_MINIMIZEBOX = 0x00020000
_WS_MAXIMIZEBOX = 0x00010000
_WS_SYSMENU = 0x00080000
_SWP_FRAME_CHANGED = 0x0020
_SWP_NO_ACTIVATE = 0x0010
_SWP_NO_MOVE = 0x0002
_SWP_NO_SIZE = 0x0001
_SWP_NO_Z_ORDER = 0x0004
_WM_NCLBUTTONDOWN = 0x00A1
_HTCAPTION = 2
_GA_ROOT = 2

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


class RepoDumperApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Repo Dumper")
        self.root.geometry("900x600")
        self.root.minsize(760, 480)

        self._messages = queue.Queue()
        self._cancel_event = None
        self._worker = None
        self._logo_image = None
        self._title_icon = None
        self._recent_paths = RecentPathsStore()
        self._history_load_failed = False
        try:
            self._recent_repositories, self._recent_outputs = (
                self._recent_paths.load()
            )
        except (OSError, ValueError) as error:
            logger.warning("Could not load recent paths: %s", error)
            self._recent_repositories = []
            self._recent_outputs = []
            self._history_load_failed = True

        self._load_icon()
        self._init_vars()
        self._configure_style()
        self._build_layout()
        if sys.platform == "win32":
            self.root.after_idle(self._configure_windows_chrome)
        if self._history_load_failed:
            self.status.set("Recent paths unavailable; enter or browse for paths")

    @staticmethod
    def resource_path(relative_path: str) -> str:
        """Resolve bundled resources both in development and PyInstaller builds."""
        base_path = getattr(
            sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        )
        return os.path.join(base_path, relative_path)

    def _load_icon(self) -> None:
        icon_path = self.resource_path(os.path.join("assets", "repo_dumper.ico"))
        try:
            self.root.iconbitmap(icon_path)
        except (OSError, tk.TclError) as error:
            logger.warning("Could not load application icon %s: %s", icon_path, error)

        logo_path = self.resource_path(os.path.join("assets", "repo_dumper.png"))
        try:
            logo = tk.PhotoImage(master=self.root, file=logo_path)
            scale = max(1, logo.width() // 64)
            self._logo_image = logo.subsample(scale, scale) if scale > 1 else logo
            self.root.iconphoto(True, self._logo_image)
        except (OSError, tk.TclError) as error:
            logger.warning("Could not load application logo %s: %s", logo_path, error)

    def _init_vars(self) -> None:
        self.repo_path = tk.StringVar()
        self.output_path = tk.StringVar()
        self.status = tk.StringVar(value="Ready")
        self.progress = tk.IntVar(value=0)

    def _configure_style(self) -> None:
        style = ttk.Style()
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

    def _build_layout(self) -> None:
        self.root.configure(bg=PALETTE["background"])
        if sys.platform == "win32":
            self._build_title_bar()

        container = ttk.Frame(
            self.root,
            style="App.TFrame",
            padding=(30, 20),
        )
        container.pack(fill="both", expand=True)

        header = ttk.Frame(container, style="App.TFrame")
        header.pack(fill="x", pady=(0, 18))
        if self._logo_image is not None:
            logo_widget = ttk.Label(
                header,
                image=self._logo_image,
                style="Logo.TLabel",
            )
            logo_widget.pack(
                side="left",
                padx=(0, 16),
            )
        heading = ttk.Frame(header, style="App.TFrame")
        heading.pack(side="left", fill="x", expand=True)
        ttk.Label(
            heading,
            text="REPOSITORY EXPORT",
            style="Eyebrow.TLabel",
        ).pack(anchor="w", pady=(0, 3))
        ttk.Label(
            heading,
            text="Repo Dumper",
            style="Title.TLabel",
        ).pack(anchor="w")
        ttk.Label(
            heading,
            text="Export repository structure and text files to one readable snapshot.",
            style="Subtitle.TLabel",
        ).pack(anchor="w", pady=(3, 0))

        self._build_path_section(container)
        self._build_action_section(container)

    def _build_title_bar(self) -> None:
        title_bar = ttk.Frame(
            self.root,
            style="TitleBar.TFrame",
            padding=(10, 0, 0, 0),
        )
        self.root.bind("<Configure>", self._on_window_configure, add="+")
        title_bar.pack(fill="x")
        title_bar.pack_propagate(False)
        title_bar.configure(height=38)
        self._title_bar = title_bar

        if self._logo_image is not None:
            self._title_icon = self._logo_image.subsample(2, 2)
            icon = ttk.Label(
                title_bar,
                image=self._title_icon,
                style="TitleBarLogo.TLabel",
            )
            icon.pack(side="left", padx=(0, 8))
            self._bind_title_bar_drag(icon)

        title = ttk.Label(
            title_bar,
            text="Repo Dumper",
            background=PALETTE["surface"],
            foreground=PALETTE["text"],
            font=("Segoe UI", 9, "bold"),
        )
        title.pack(side="left", fill="y")
        self._bind_title_bar_drag(title)
        self._bind_title_bar_drag(title_bar)

        controls = ttk.Frame(title_bar, style="TitleBar.TFrame")
        controls.pack(side="right", fill="y")
        self.minimize_button = self._create_window_control(
            controls,
            text="—",
            command=self._minimize_window,
            label="Minimize",
        )
        self.maximize_button = self._create_window_control(
            controls,
            text="□",
            command=self._toggle_maximize,
            label="Maximize",
        )
        self.close_button = self._create_window_control(
            controls,
            text="×",
            command=self.root.destroy,
            label="Close",
            close=True,
        )

        self._title_separator = tk.Frame(
            self.root,
            background=PALETTE["border"],
            height=1,
        )
        self._title_separator.pack(fill="x")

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

    def _bind_title_bar_drag(self, widget: tk.Widget) -> None:
        widget.bind("<ButtonPress-1>", self._start_title_bar_drag)
        widget.bind("<Double-Button-1>", self._toggle_maximize_from_title_bar)

    def _start_title_bar_drag(self, event: tk.Event) -> None:
        if self.root.state() == "zoomed":
            return
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        user32.ReleaseCapture()
        post_message = user32.PostMessageW
        post_message.argtypes = [
            ctypes.c_void_p,
            ctypes.c_uint,
            ctypes.c_size_t,
            ctypes.c_ssize_t,
        ]
        post_message.restype = ctypes.c_bool
        screen_coordinates = (
            (event.y_root & 0xFFFF) << 16
        ) | (event.x_root & 0xFFFF)
        # Queue the native move loop after this Tk callback returns.
        if not post_message(
            self._windows_top_level_handle(event.widget),
            _WM_NCLBUTTONDOWN,
            _HTCAPTION,
            screen_coordinates,
        ):
            error = ctypes.WinError(ctypes.get_last_error())
            logger.warning("Could not start native title-bar dragging: %s", error)

    def _toggle_maximize_from_title_bar(self, event: tk.Event) -> None:
        if event.widget.winfo_toplevel() is self.root:
            self._toggle_maximize()

    def _windows_top_level_handle(self, widget: tk.Misc) -> int:
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        get_ancestor = user32.GetAncestor
        get_ancestor.argtypes = [ctypes.c_void_p, ctypes.c_uint]
        get_ancestor.restype = ctypes.c_void_p
        window = get_ancestor(widget.winfo_id(), _GA_ROOT)
        if not window:
            error_code = ctypes.get_last_error()
            if error_code:
                raise ctypes.WinError(error_code)
            raise OSError("Could not identify the top-level Repo Dumper window")
        return window

    def _configure_windows_chrome(self) -> None:
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        get_window_long = user32.GetWindowLongW
        get_window_long.argtypes = [ctypes.c_void_p, ctypes.c_int]
        get_window_long.restype = ctypes.c_long
        set_window_long = user32.SetWindowLongW
        set_window_long.argtypes = [
            ctypes.c_void_p,
            ctypes.c_int,
            ctypes.c_long,
        ]
        set_window_long.restype = ctypes.c_long
        set_window_pos = user32.SetWindowPos
        set_window_pos.argtypes = [
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_uint,
        ]
        set_window_pos.restype = ctypes.c_bool

        try:
            window = self._windows_top_level_handle(self.root)
        except OSError as error:
            logger.warning("Could not identify the application window: %s", error)
            self._hide_custom_title_bar()
            return

        ctypes.set_last_error(0)
        window_style = get_window_long(window, _GWL_STYLE)
        if window_style == 0 and ctypes.get_last_error():
            error = ctypes.WinError(ctypes.get_last_error())
            logger.warning("Could not read the native window style: %s", error)
            self._hide_custom_title_bar()
            return

        window_style = (
            window_style & ~_WS_CAPTION
        ) | _WS_THICKFRAME | _WS_MINIMIZEBOX | _WS_MAXIMIZEBOX | _WS_SYSMENU
        ctypes.set_last_error(0)
        previous_style = set_window_long(window, _GWL_STYLE, window_style)
        if previous_style == 0 and ctypes.get_last_error():
            error = ctypes.WinError(ctypes.get_last_error())
            logger.warning("Could not remove the native window caption: %s", error)
            self._hide_custom_title_bar()
            return

        if not set_window_pos(
            window,
            None,
            0,
            0,
            0,
            0,
            _SWP_NO_SIZE
            | _SWP_NO_MOVE
            | _SWP_NO_Z_ORDER
            | _SWP_NO_ACTIVATE
            | _SWP_FRAME_CHANGED,
        ):
            error = ctypes.WinError(ctypes.get_last_error())
            logger.warning("Could not apply the custom window frame: %s", error)
            return

        self._update_maximize_button()

    def _hide_custom_title_bar(self) -> None:
        self._title_bar.pack_forget()
        self._title_separator.pack_forget()

    def _minimize_window(self) -> None:
        self.root.iconify()

    def _toggle_maximize(self) -> None:
        if self.root.state() == "zoomed":
            self.root.state("normal")
        else:
            self.root.state("zoomed")
        self._update_maximize_button()

    def _on_window_configure(self, event: tk.Event) -> None:
        if event.widget is self.root:
            self._update_maximize_button()

    def _update_maximize_button(self) -> None:
        if not hasattr(self, "maximize_button"):
            return
        maximized = self.root.state() == "zoomed"
        self.maximize_button.configure(
            text="❐" if maximized else "□",
        )

    def _build_path_section(self, parent: ttk.Frame) -> None:
        frame = ttk.Frame(parent, style="Card.TFrame", padding=(18, 14))
        frame.pack(fill="x")
        ttk.Label(
            frame,
            text="Choose locations",
            style="Section.TLabel",
        ).grid(row=0, column=0, columnspan=2, sticky="w")
        ttk.Label(
            frame,
            text="Pick a recent path from a dropdown, type one, or browse.",
            style="Helper.TLabel",
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(3, 10))

        ttk.Label(frame, text="REPOSITORY FOLDER", style="Field.TLabel").grid(
            row=2, column=0, sticky="w", pady=(0, 5)
        )
        self.repo_combo = ttk.Combobox(
            frame,
            textvariable=self.repo_path,
            values=self._recent_repositories,
            state="normal",
            height=8,
            style="Path.TCombobox",
        )
        self.repo_combo.grid(row=3, column=0, sticky="ew", padx=(0, 12))
        ttk.Button(
            frame,
            text="Browse",
            style="Secondary.TButton",
            command=self._browse_repo,
        ).grid(
            row=3,
            column=1,
        )

        ttk.Label(frame, text="OUTPUT FILE", style="Field.TLabel").grid(
            row=4, column=0, sticky="w", pady=(11, 5)
        )
        self.output_combo = ttk.Combobox(
            frame,
            textvariable=self.output_path,
            values=self._recent_outputs,
            state="normal",
            height=8,
            style="Path.TCombobox",
        )
        self.output_combo.grid(row=5, column=0, sticky="ew", padx=(0, 12))
        ttk.Button(
            frame,
            text="Save As",
            style="Secondary.TButton",
            command=self._browse_output,
        ).grid(
            row=5,
            column=1,
        )
        frame.columnconfigure(0, weight=1)

    def _build_action_section(self, parent: ttk.Frame) -> None:
        frame = ttk.Frame(parent, style="Card.TFrame", padding=(18, 14))
        frame.pack(fill="x", pady=(14, 0))
        action_row = ttk.Frame(frame, style="CardContent.TFrame")
        action_row.pack(fill="x")
        action_row.columnconfigure(0, weight=1)
        copy = ttk.Frame(action_row, style="CardContent.TFrame")
        copy.grid(row=0, column=0, sticky="ew")
        ttk.Label(copy, text="Ready to export", style="Section.TLabel").pack(
            anchor="w"
        )
        ttk.Label(
            copy,
            text="Scanning runs in the background. You can cancel at any time.",
            style="Helper.TLabel",
            wraplength=340,
            justify="left",
        ).pack(anchor="w", pady=(4, 0))
        actions = ttk.Frame(action_row, style="CardContent.TFrame")
        actions.grid(row=0, column=1, sticky="e", padx=(16, 0))
        self.generate_btn = ttk.Button(
            actions,
            text="Generate Repository Dump",
            style="Primary.TButton",
            command=self._start,
        )
        self.generate_btn.pack(side="right")
        self.cancel_btn = ttk.Button(
            actions,
            text="Cancel",
            style="Secondary.TButton",
            command=self._cancel,
            state="disabled",
        )
        self.cancel_btn.pack(side="right", padx=(0, 12))

        self.progress_bar = ttk.Progressbar(
            frame,
            variable=self.progress,
            maximum=100,
            mode="indeterminate",
        )
        self.progress_bar.pack(fill="x", pady=(14, 8))
        self._build_status_bar(frame)

    def _build_status_bar(self, parent: ttk.Frame) -> None:
        ttk.Label(
            parent,
            textvariable=self.status,
            style="Status.TLabel",
        ).pack(anchor="w")
        ttk.Label(
            parent,
            text="Before sharing a dump, review it for sensitive information.",
            style="Privacy.TLabel",
        ).pack(anchor="w", pady=(8, 0))

    def _browse_repo(self) -> None:
        path = filedialog.askdirectory()
        if path:
            self.repo_path.set(path)

    def _browse_output(self) -> None:
        path = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[("Text Files", "*.txt")],
        )
        if path:
            self.output_path.set(path)

    def _start(self) -> None:
        repo_path = os.path.abspath(self.repo_path.get().strip())
        output_path = os.path.abspath(self.output_path.get().strip())
        if not self.repo_path.get().strip() or not self.output_path.get().strip():
            messagebox.showerror("Error", "Select a repository and output file")
            return
        if not os.path.isdir(repo_path):
            messagebox.showerror("Error", "The selected repository folder does not exist")
            return
        if os.path.isdir(output_path):
            messagebox.showerror("Error", "Choose a file path for the output")
            return

        try:
            self._recent_paths.record(repo_path, output_path)
        except OSError as error:
            logger.warning("Could not save recent paths: %s", error)
            messagebox.showwarning(
                "Recent paths not saved",
                "The export will continue, but recent paths could not be saved "
                f"on this device.\n\n{error}",
            )
        self.repo_combo.configure(values=self._recent_paths.repositories)
        self.output_combo.configure(values=self._recent_paths.outputs)

        self._cancel_event = threading.Event()
        self.generate_btn.config(state="disabled")
        self.cancel_btn.config(state="normal")
        self.progress.set(0)
        self.progress_bar.configure(mode="indeterminate")
        self.progress_bar.start(10)
        self.status.set("Scanning repository...")

        self._worker = threading.Thread(
            target=self._run,
            args=(repo_path, output_path, self._cancel_event),
            daemon=True,
        )
        self._worker.start()
        self.root.after(100, self._process_worker_messages)

    def _run(
        self,
        repo_path: str,
        output_path: str,
        cancel_event: threading.Event,
    ) -> None:
        last_scan_update = 0.0
        last_write_update = 0.0

        def report_scan_progress(path: str) -> None:
            nonlocal last_scan_update
            now = time.monotonic()
            if now - last_scan_update >= 0.1:
                self._messages.put(("scan", path))
                last_scan_update = now

        def report_write_progress(done: int, total: int) -> None:
            nonlocal last_write_update
            now = time.monotonic()
            if now - last_write_update >= 0.1 or done == total:
                self._messages.put(("write_progress", (done, total)))
                last_write_update = now

        try:
            structure, contents, stats = scan_repository(
                repo_path,
                progress_callback=report_scan_progress,
                cancel_event=cancel_event,
                exclude_paths=(output_path,),
            )
            self._messages.put(("writing", len(contents)))
            write_output_file(
                output_path,
                structure,
                contents,
                stats,
                progress_callback=report_write_progress,
                cancel_event=cancel_event,
            )
            self._messages.put(("success", None))
        except CancelledError:
            self._messages.put(("cancelled", None))
        except Exception as error:
            logger.exception("Repository dump failed")
            self._messages.put(("error", str(error)))

    def _process_worker_messages(self) -> None:
        finished = False
        while True:
            try:
                message, payload = self._messages.get_nowait()
            except queue.Empty:
                break

            if message == "scan":
                self.status.set(f"Scanning: {payload}")
            elif message == "writing":
                self.progress_bar.stop()
                self.progress_bar.configure(
                    mode="determinate",
                    maximum=max(payload, 1),
                )
                self.progress.set(0)
                self.status.set(f"Writing {payload} files...")
            elif message == "write_progress":
                done, total = payload
                self.progress_bar.configure(maximum=max(total, 1))
                self.progress.set(done)
            elif message == "success":
                self._success()
                finished = True
            elif message == "cancelled":
                self._cancelled()
                finished = True
            elif message == "error":
                self._error(payload)
                finished = True

        if not finished and self._worker is not None and self._worker.is_alive():
            self.root.after(100, self._process_worker_messages)

    def _cancel(self) -> None:
        if self._cancel_event is not None:
            self._cancel_event.set()
            self.cancel_btn.config(state="disabled")
            self.status.set("Cancelling...")

    def _reset_actions(self) -> None:
        self.progress_bar.stop()
        self.generate_btn.config(state="normal")
        self.cancel_btn.config(state="disabled")
        self._worker = None
        self._cancel_event = None

    def _success(self) -> None:
        self._reset_actions()
        self.status.set("Completed successfully")
        messagebox.showinfo("Success", "Repository dump created!")

    def _cancelled(self) -> None:
        self._reset_actions()
        self.progress.set(0)
        self.status.set("Export cancelled")

    def _error(self, error: str) -> None:
        self._reset_actions()
        self.progress.set(0)
        self.status.set("Failed")
        messagebox.showerror("Error", error)
