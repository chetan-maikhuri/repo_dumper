import ctypes
import logging
import os
import tkinter as tk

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


def apply_windows_chrome(root: tk.Misc) -> bool:
    if os.name != "nt":
        return False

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
        window = _top_level_handle(root)
    except OSError as error:
        logger.warning("Could not identify the application window: %s", error)
        return False

    ctypes.set_last_error(0)
    window_style = get_window_long(window, _GWL_STYLE)
    if window_style == 0 and ctypes.get_last_error():
        error = ctypes.WinError(ctypes.get_last_error())
        logger.warning("Could not read the native window style: %s", error)
        return False

    updated_style = (
        window_style & ~_WS_CAPTION
    ) | _WS_THICKFRAME | _WS_MINIMIZEBOX | _WS_MAXIMIZEBOX | _WS_SYSMENU
    ctypes.set_last_error(0)
    previous_style = set_window_long(window, _GWL_STYLE, updated_style)
    if previous_style == 0 and ctypes.get_last_error():
        error = ctypes.WinError(ctypes.get_last_error())
        logger.warning("Could not remove the native window caption: %s", error)
        return False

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

    return True


def start_native_titlebar_drag(widget: tk.Misc, event: tk.Event) -> None:
    if os.name != "nt" or widget.winfo_toplevel().state() == "zoomed":
        return

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    release_capture = user32.ReleaseCapture
    release_capture.argtypes = []
    release_capture.restype = ctypes.c_bool
    release_capture()

    post_message = user32.PostMessageW
    post_message.argtypes = [
        ctypes.c_void_p,
        ctypes.c_uint,
        ctypes.c_size_t,
        ctypes.c_ssize_t,
    ]
    post_message.restype = ctypes.c_bool
    screen_coordinates = ((event.y_root & 0xFFFF) << 16) | (event.x_root & 0xFFFF)
    if not post_message(
        _top_level_handle(widget),
        _WM_NCLBUTTONDOWN,
        _HTCAPTION,
        screen_coordinates,
    ):
        error = ctypes.WinError(ctypes.get_last_error())
        logger.warning("Could not start native title-bar dragging: %s", error)


def _top_level_handle(widget: tk.Misc) -> int:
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
