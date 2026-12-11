"""Mouse hit-testing and screen coordinates for the compact desktop overlay."""

import ctypes
from ctypes import wintypes
import sys

WINDOWS = sys.platform == "win32"
CLICK_THROUGH = 0x00000020  # WS_EX_TRANSPARENT on a layered window
EX_STYLE = -20  # GWL_EXSTYLE
ROOT_WINDOW = 2  # GA_ROOT
NO_SIZE = 0x0001
NO_MOVE = 0x0002
NO_Z_ORDER = 0x0004
NO_ACTIVATE = 0x0010
FRAME_CHANGED = 0x0020

if WINDOWS:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    get_ancestor = user32.GetAncestor
    get_ancestor.argtypes = (wintypes.HWND, wintypes.UINT)
    get_ancestor.restype = wintypes.HWND

    get_window_long = getattr(user32, "GetWindowLongPtrW", user32.GetWindowLongW)
    get_window_long.argtypes = (wintypes.HWND, ctypes.c_int)
    get_window_long.restype = ctypes.c_ssize_t

    set_window_long = getattr(user32, "SetWindowLongPtrW", user32.SetWindowLongW)
    set_window_long.argtypes = (wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t)
    set_window_long.restype = ctypes.c_ssize_t

    set_window_pos = user32.SetWindowPos
    set_window_pos.argtypes = (wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                               ctypes.c_int, ctypes.c_int, wintypes.UINT)
    set_window_pos.restype = wintypes.BOOL
    monitor_from_point = user32.MonitorFromPoint
    monitor_from_point.argtypes = (wintypes.POINT, wintypes.DWORD)
    monitor_from_point.restype = wintypes.HANDLE


def window_handle(window):
    handle = window.winfo_id()
    return get_ancestor(handle, ROOT_WINDOW) or handle


def set_click_through(window, enabled):
    if not WINDOWS:
        return
    handle = window_handle(window)
    style = get_window_long(handle, EX_STYLE)
    updated = style | CLICK_THROUGH if enabled else style & ~CLICK_THROUGH
    if style == updated:
        return
    ctypes.set_last_error(0)
    previous = set_window_long(handle, EX_STYLE, updated)
    if previous == 0 and ctypes.get_last_error():
        raise ctypes.WinError(ctypes.get_last_error())
    if not set_window_pos(handle, None, 0, 0, 0, 0, NO_MOVE | NO_SIZE | NO_Z_ORDER | NO_ACTIVATE | FRAME_CHANGED):
        raise ctypes.WinError(ctypes.get_last_error())


def move_window(window, x, y):
    if WINDOWS:
        # Absolute coordinates also cover monitors to the left of the primary display.
        if not set_window_pos(window_handle(window), None, x, y, 0, 0, NO_SIZE | NO_Z_ORDER | NO_ACTIVATE):
            raise ctypes.WinError(ctypes.get_last_error())
    else:
        window.geometry(f"{x:+d}{y:+d}")


def point_on_screen(window, x, y):
    if WINDOWS:
        return bool(monitor_from_point(wintypes.POINT(x, y), 0))
    return 0 <= x < window.winfo_screenwidth() and 0 <= y < window.winfo_screenheight()
