"""
Thin abstraction over platform-specific capabilities.
On Linux/Mac, Windows-only features are no-ops with logged warnings.
"""
import os
import logging

IS_WINDOWS = os.name == "nt"
log = logging.getLogger(__name__)


def set_window_capture_excluded(hwnd: int, exclude: bool) -> bool:
    """Hide/show a window from Windows screen capture (Win32 only)."""
    if not IS_WINDOWS:
        log.debug("set_window_capture_excluded: no-op on non-Windows")
        return False
    try:
        import ctypes
        WDA_EXCLUDEFROMCAPTURE = 0x00000011
        WDA_NONE = 0x00000000
        affinity = WDA_EXCLUDEFROMCAPTURE if exclude else WDA_NONE
        result = ctypes.windll.user32.SetWindowDisplayAffinity(hwnd, affinity)
        if not result:
            log.warning("SetWindowDisplayAffinity failed for hwnd=%s", hwnd)
        return bool(result)
    except Exception as exc:
        log.warning("Capture exclusion unavailable: %s", exc)
        return False


def register_hotkey(hotkey_id: int, modifiers: int, vk: int) -> bool:
    """Register a system-wide hotkey (Win32 only)."""
    if not IS_WINDOWS:
        log.debug("register_hotkey: no-op on non-Windows")
        return False
    try:
        import ctypes
        result = ctypes.windll.user32.RegisterHotKey(None, hotkey_id, modifiers, vk)
        return bool(result)
    except Exception as exc:
        log.warning("RegisterHotKey failed: %s", exc)
        return False


def unregister_hotkey(hotkey_id: int) -> bool:
    if not IS_WINDOWS:
        return False
    try:
        import ctypes
        return bool(ctypes.windll.user32.UnregisterHotKey(None, hotkey_id))
    except Exception:
        return False


def get_active_window_rect() -> tuple[int, int, int, int] | None:
    """
    Return (left, top, right, bottom) of the foreground window in screen pixels.
    Returns None if unavailable; caller should fall back to full-screen capture.
    """
    if IS_WINDOWS:
        return _active_window_rect_win32()
    return _active_window_rect_linux()


def get_active_window_title() -> str:
    """Return the title text of the foreground window, or '' on failure."""
    if IS_WINDOWS:
        return _active_window_title_win32()
    return _active_window_title_linux()


def _active_window_rect_win32() -> tuple[int, int, int, int] | None:
    try:
        import ctypes
        import ctypes.wintypes
        hwnd = ctypes.windll.user32.GetForegroundWindow()
        rect = ctypes.wintypes.RECT()
        ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(rect))
        if rect.right <= rect.left or rect.bottom <= rect.top:
            return None
        return rect.left, rect.top, rect.right, rect.bottom
    except Exception as exc:
        log.warning("GetWindowRect failed: %s", exc)
        return None


def _active_window_title_win32() -> str:
    try:
        import ctypes
        hwnd = ctypes.windll.user32.GetForegroundWindow()
        length = ctypes.windll.user32.GetWindowTextLengthW(hwnd)
        buf = ctypes.create_unicode_buffer(length + 1)
        ctypes.windll.user32.GetWindowTextW(hwnd, buf, length + 1)
        return buf.value
    except Exception:
        return ""


def _active_window_rect_linux() -> tuple[int, int, int, int] | None:
    try:
        import subprocess
        wid = subprocess.run(
            ["xdotool", "getactivewindow"],
            capture_output=True, text=True, timeout=2,
        )
        if wid.returncode != 0:
            return None
        geo = subprocess.run(
            ["xdotool", "getwindowgeometry", "--shell", wid.stdout.strip()],
            capture_output=True, text=True, timeout=2,
        )
        if geo.returncode != 0:
            return None
        vals: dict[str, int] = {}
        for line in geo.stdout.splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                try:
                    vals[k.strip()] = int(v.strip())
                except ValueError:
                    pass
        x, y = vals.get("X", 0), vals.get("Y", 0)
        w, h = vals.get("WIDTH", 0), vals.get("HEIGHT", 0)
        if w <= 0 or h <= 0:
            return None
        return x, y, x + w, y + h
    except FileNotFoundError:
        log.debug("xdotool not found — active window capture unavailable on this Linux system")
        return None
    except Exception as exc:
        log.debug("xdotool window geometry failed: %s", exc)
        return None


def _active_window_title_linux() -> str:
    try:
        import subprocess
        wid = subprocess.run(
            ["xdotool", "getactivewindow", "getwindowname"],
            capture_output=True, text=True, timeout=2,
        )
        return wid.stdout.strip() if wid.returncode == 0 else ""
    except Exception:
        return ""


def set_startup_on_login(app_name: str, exe_path: str, enable: bool) -> bool:
    """Add/remove app from HKCU Run registry key (Win32 only)."""
    if not IS_WINDOWS:
        log.debug("set_startup_on_login: no-op on non-Windows")
        return False
    try:
        import winreg
        key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0,
                            winreg.KEY_SET_VALUE) as key:
            if enable:
                winreg.SetValueEx(key, app_name, 0, winreg.REG_SZ, exe_path)
            else:
                try:
                    winreg.DeleteValue(key, app_name)
                except FileNotFoundError:
                    pass
        return True
    except Exception as exc:
        log.warning("Startup registration failed: %s", exc)
        return False
