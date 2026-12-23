import ctypes
import logging
import sys
import tkinter as tk

from ui.main_window import RepoDumperApp

logger = logging.getLogger(__name__)
WINDOWS_APP_USER_MODEL_ID = "Chetan.RepoDumper"


def configure_windows_app_identity() -> None:
    if sys.platform != "win32":
        return

    try:
        shell32 = ctypes.WinDLL("shell32", use_last_error=True)
        set_app_id = shell32.SetCurrentProcessExplicitAppUserModelID
        set_app_id.argtypes = [ctypes.c_wchar_p]
        set_app_id.restype = ctypes.c_long
        result = set_app_id(WINDOWS_APP_USER_MODEL_ID)
    except (AttributeError, OSError) as error:
        logger.warning("Could not set the Windows application identity: %s", error)
        return

    if result != 0:
        logger.warning(
            "Could not set the Windows application identity (HRESULT 0x%08X)",
            result,
        )


def main() -> None:
    configure_windows_app_identity()
    root = tk.Tk()
    application = RepoDumperApp(root)
    application.root.mainloop()


if __name__ == "__main__":
    main()
