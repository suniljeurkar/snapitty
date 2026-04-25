"""
Global hotkey management.
On Windows: uses Win32 RegisterHotKey / low-level keyboard hooks.
On other platforms: no-op stubs (for development/testing on Linux/Mac).

Hotkey IDs (arbitrary constants, must be unique per process):
  1 = Capture (default: Print Screen or Ctrl+Alt+S)
  2 = Capture More      (Shift+Print Screen)
  3 = Start Next Case   (Ctrl+Alt+N)
  4 = Edit Step Title   (Ctrl+Alt+T)
  5 = Pause Batch       (Ctrl+Alt+P)
  6 = Open Workspace    (Ctrl+Alt+W)
"""
import logging
from typing import Callable

from ..utils.platform_compat import IS_WINDOWS, register_hotkey, unregister_hotkey

log = logging.getLogger(__name__)

# Modifier key constants (Win32 values)
MOD_ALT = 0x0001
MOD_CTRL = 0x0002
MOD_SHIFT = 0x0004

# VK codes
VK_SNAPSHOT = 0x2C  # Print Screen
VK_N = 0x4E
VK_T = 0x54
VK_P = 0x50
VK_W = 0x57
VK_S = 0x53

HOTKEY_CAPTURE = 1
HOTKEY_CAPTURE_MORE = 2
HOTKEY_NEXT_BLOCK = 3
HOTKEY_EDIT_TITLE = 4
HOTKEY_PAUSE = 5
HOTKEY_OPEN_WORKSPACE = 6

_callbacks: dict[int, Callable] = {}
_registered: set[int] = set()


def register_defaults(
    on_capture: Callable,
    on_capture_more: Callable,
    on_next_block: Callable,
    on_edit_title: Callable,
    on_pause: Callable,
    override_print_screen: bool = True,
) -> dict[int, bool]:
    results = {}
    pairs = [
        (HOTKEY_CAPTURE, MOD_CTRL | MOD_ALT if not override_print_screen else 0, VK_S if not override_print_screen else VK_SNAPSHOT, on_capture),
        (HOTKEY_CAPTURE_MORE, MOD_SHIFT, VK_SNAPSHOT, on_capture_more),
        (HOTKEY_NEXT_BLOCK, MOD_CTRL | MOD_ALT, VK_N, on_next_block),
        (HOTKEY_EDIT_TITLE, MOD_CTRL | MOD_ALT, VK_T, on_edit_title),
        (HOTKEY_PAUSE, MOD_CTRL | MOD_ALT, VK_P, on_pause),
    ]
    for hid, mods, vk, cb in pairs:
        ok = _register(hid, mods, vk, cb)
        results[hid] = ok
    return results


def _register(hotkey_id: int, modifiers: int, vk: int, callback: Callable) -> bool:
    ok = register_hotkey(hotkey_id, modifiers, vk)
    if ok:
        _callbacks[hotkey_id] = callback
        _registered.add(hotkey_id)
        log.info("Hotkey %d registered (vk=0x%02X)", hotkey_id, vk)
    else:
        log.warning("Hotkey %d registration failed (vk=0x%02X)", hotkey_id, vk)
    return ok


def unregister_all() -> None:
    for hid in list(_registered):
        unregister_hotkey(hid)
    _registered.clear()
    _callbacks.clear()


def dispatch(hotkey_id: int) -> None:
    cb = _callbacks.get(hotkey_id)
    if cb:
        try:
            cb()
        except Exception as exc:
            log.error("Hotkey %d callback error: %s", hotkey_id, exc)
