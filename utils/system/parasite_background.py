"""Run a thread's disk reads at Windows' low I/O priority.

The game index (injection/core/backend.py, warm_index) reads every game WAD once per game
version, a few GB. On a new PC or after a patch it runs while the League client is open, and
at normal priority its reads slowed the client down. At low I/O priority Windows serves the
client's reads first; the index takes what is left.

Only the I/O priority changes, not the CPU priority: a thread Windows rarely schedules could
hold Python's interpreter lock and stall the rest of Parasite (Windows' background mode,
THREAD_MODE_BACKGROUND_BEGIN, lowers both).
"""

from __future__ import annotations

import contextlib
import sys

THREAD_IO_PRIORITY = 22  # THREADINFOCLASS ThreadIoPriority
IO_PRIORITY_LOW = 1
IO_PRIORITY_NORMAL = 2


def _set_io_priority(value: int) -> bool:
    try:
        import ctypes
        from ctypes import wintypes
        ntdll = ctypes.WinDLL("ntdll")
        kernel32 = ctypes.WinDLL("kernel32")
        kernel32.GetCurrentThread.restype = wintypes.HANDLE
        ntdll.NtSetInformationThread.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.ULONG]
        ntdll.NtSetInformationThread.restype = ctypes.c_long
        priority = ctypes.c_ulong(value)
        status = ntdll.NtSetInformationThread(kernel32.GetCurrentThread(), THREAD_IO_PRIORITY,
                                              ctypes.byref(priority), ctypes.sizeof(priority))
        return status == 0
    except Exception:  # noqa: BLE001 - the reads keep normal priority then
        return False


@contextlib.contextmanager
def low_io_priority():
    """The calling thread's disk reads at low priority for the block (nothing outside Windows)."""
    lowered = sys.platform == "win32" and _set_io_priority(IO_PRIORITY_LOW)
    try:
        yield lowered
    finally:
        if lowered:
            _set_io_priority(IO_PRIORITY_NORMAL)
