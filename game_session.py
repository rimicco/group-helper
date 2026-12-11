"""Read the endpoint recorded by the running Star Citizen client on Windows."""

from dataclasses import dataclass
from pathlib import Path
import re
import sys

TEST_CHANNELS = frozenset({"PTU", "EPTU", "TECH-PREVIEW"})
GAME_CHANNELS = TEST_CHANNELS | {"LIVE", "HOTFIX"}
SERVICE_STARTED = re.compile(
    rb"<GameTelemetry>[ \t]+Local services server is running on[ \t]+"
    rb"(?:127\.0\.0\.1|localhost):([0-9]{1,5})(?=[ \t\r\n]|$)",
    re.IGNORECASE,
)
LOG_SECTION_BYTES = 256 * 1024


@dataclass(frozen=True)
class GameSession:
    running: bool | None = None
    channel: str = ""
    log_readable: bool = False
    port: int | None = None


def service_port(log):
    found = SERVICE_STARTED.findall(log)
    return next((int(port) for port in reversed(found) if 1 <= int(port) <= 65535), None)


def inspect_game_session():
    if sys.platform != "win32":
        return GameSession()
    try:
        executable = windows_process_image("StarCitizen.exe")
    except OSError:
        return GameSession()
    if executable is None:
        return GameSession(running=False)
    if not executable:
        return GameSession(running=True)

    folder = executable.parent
    if folder.name.casefold() == "bin64":
        folder = folder.parent
    channel = folder.name.upper()
    channel = channel if channel in GAME_CHANNELS else ""
    try:
        with (folder / "Game.log").open("rb") as log:
            size = log.seek(0, 2)
            log.seek(0)
            start = log.read(LOG_SECTION_BYTES)
            log.seek(max(len(start), size - LOG_SECTION_BYTES))
            end = log.read(LOG_SECTION_BYTES)
    except OSError:
        return GameSession(running=True, channel=channel)
    return GameSession(running=True, channel=channel, log_readable=True,
                       port=service_port(end) or service_port(start))


def windows_process_image(name):
    """Return an executable path, an empty string for denied access, or None if absent."""
    import ctypes
    from ctypes import wintypes

    class ProcessEntry(ctypes.Structure):
        _fields_ = [
            ("size", wintypes.DWORD), ("usage", wintypes.DWORD), ("pid", wintypes.DWORD),
            ("default_heap", ctypes.c_size_t), ("module_id", wintypes.DWORD),
            ("threads", wintypes.DWORD), ("parent_pid", wintypes.DWORD),
            ("priority", wintypes.LONG), ("flags", wintypes.DWORD), ("name", wintypes.WCHAR * 260),
        ]

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    snapshot = kernel32.CreateToolhelp32Snapshot
    snapshot.argtypes = (wintypes.DWORD, wintypes.DWORD)
    snapshot.restype = wintypes.HANDLE
    first, advance = kernel32.Process32FirstW, kernel32.Process32NextW
    first.argtypes = advance.argtypes = (wintypes.HANDLE, ctypes.POINTER(ProcessEntry))
    first.restype = advance.restype = wintypes.BOOL
    open_process = kernel32.OpenProcess
    open_process.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    open_process.restype = wintypes.HANDLE
    process_image = kernel32.QueryFullProcessImageNameW
    process_image.argtypes = (wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD))
    process_image.restype = wintypes.BOOL
    close_handle = kernel32.CloseHandle
    close_handle.argtypes = (wintypes.HANDLE,)
    close_handle.restype = wintypes.BOOL

    processes = snapshot(0x00000002, 0)  # TH32CS_SNAPPROCESS
    if processes == ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    found = False
    try:
        entry = ProcessEntry(size=ctypes.sizeof(ProcessEntry))
        if not first(processes, ctypes.byref(entry)):
            raise ctypes.WinError(ctypes.get_last_error())
        while True:
            if entry.name.casefold() == name.casefold():
                found = True
                handle = open_process(0x1000, False, entry.pid)  # PROCESS_QUERY_LIMITED_INFORMATION
                if handle:
                    try:
                        buffer = ctypes.create_unicode_buffer(32768)
                        length = wintypes.DWORD(len(buffer))
                        if process_image(handle, 0, buffer, ctypes.byref(length)):
                            return Path(buffer.value)
                    finally:
                        close_handle(handle)
            if not advance(processes, ctypes.byref(entry)):
                error = ctypes.get_last_error()
                if error != 18:  # ERROR_NO_MORE_FILES
                    raise ctypes.WinError(error)
                return "" if found else None
    finally:
        close_handle(processes)
