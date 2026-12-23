import logging
import os
import queue
import sys
import threading
import time
import tkinter as tk
from concurrent.futures import CancelledError
from tkinter import filedialog, messagebox, ttk

from core.scanner import scan_repository
from core.writer import write_output_file
from utils.recent_paths import RecentPathsStore

logger = logging.getLogger(__name__)


class RepoDumperApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Repo Dumper")
        self.root.geometry("820x460")
        self.root.minsize(820, 460)

        self._messages = queue.Queue()
        self._cancel_event = None
        self._worker = None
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

    def _init_vars(self) -> None:
        self.repo_path = tk.StringVar()
        self.output_path = tk.StringVar()
        self.status = tk.StringVar(value="Ready")
        self.progress = tk.IntVar(value=0)

    def _configure_style(self) -> None:
        style = ttk.Style()
        style.theme_use("default")

        style.configure("Card.TFrame", background="#1e1e1e")
        style.configure(
            "Title.TLabel",
            background="#1e1e1e",
            foreground="#ffffff",
            font=("Segoe UI", 16, "bold"),
        )
        style.configure(
            "Text.TLabel",
            background="#1e1e1e",
            foreground="#cfcfcf",
            font=("Segoe UI", 10),
        )
        style.configure(
            "Primary.TButton",
            font=("Segoe UI", 11, "bold"),
            padding=10,
        )

    def _build_layout(self) -> None:
        self.root.configure(bg="#121212")
        container = ttk.Frame(self.root, style="Card.TFrame", padding=24)
        container.pack(fill="both", expand=True)

        ttk.Label(
            container,
            text="Git Repository Dumper",
            style="Title.TLabel",
        ).pack(anchor="w", pady=(0, 6))
        ttk.Label(
            container,
            text="Choose recent paths from the dropdowns or browse for new locations",
            style="Text.TLabel",
        ).pack(anchor="w", pady=(0, 20))

        self._build_path_section(container)
        self._build_action_section(container)
        self._build_status_bar(container)

    def _build_path_section(self, parent: ttk.Frame) -> None:
        frame = ttk.Frame(parent, style="Card.TFrame")
        frame.pack(fill="x", pady=10)

        ttk.Label(frame, text="Repository Folder", style="Text.TLabel").grid(
            row=0, column=0, sticky="w"
        )
        self.repo_combo = ttk.Combobox(
            frame,
            textvariable=self.repo_path,
            values=self._recent_repositories,
            state="normal",
            height=8,
        )
        self.repo_combo.grid(
            row=1, column=0, sticky="ew", padx=(0, 10)
        )
        ttk.Button(frame, text="Browse", command=self._browse_repo).grid(
            row=1, column=1
        )

        ttk.Label(frame, text="Output File", style="Text.TLabel").grid(
            row=2, column=0, sticky="w", pady=(12, 0)
        )
        self.output_combo = ttk.Combobox(
            frame,
            textvariable=self.output_path,
            values=self._recent_outputs,
            state="normal",
            height=8,
        )
        self.output_combo.grid(
            row=3, column=0, sticky="ew", padx=(0, 10)
        )
        ttk.Button(frame, text="Save As", command=self._browse_output).grid(
            row=3, column=1
        )
        frame.columnconfigure(0, weight=1)

    def _build_action_section(self, parent: ttk.Frame) -> None:
        frame = ttk.Frame(parent, style="Card.TFrame")
        frame.pack(fill="x", pady=25)

        self.generate_btn = ttk.Button(
            frame,
            text="Generate Repository Dump",
            style="Primary.TButton",
            command=self._start,
        )
        self.generate_btn.pack(fill="x")
        self.cancel_btn = ttk.Button(
            frame,
            text="Cancel",
            command=self._cancel,
            state="disabled",
        )
        self.cancel_btn.pack(fill="x", pady=(8, 0))

        self.progress_bar = ttk.Progressbar(
            frame,
            variable=self.progress,
            maximum=100,
            mode="indeterminate",
        )
        self.progress_bar.pack(fill="x", pady=10)

    def _build_status_bar(self, parent: ttk.Frame) -> None:
        ttk.Label(
            parent,
            textvariable=self.status,
            style="Text.TLabel",
        ).pack(anchor="w", pady=(10, 0))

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
