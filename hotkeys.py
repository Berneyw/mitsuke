"""Hotkey parsing, normalization, formatting, and Win32 key-state matching (toolkit-free)."""
import ctypes
import os
from dataclasses import dataclass

MOD_ORDER = ("ctrl", "alt", "shift")
MOD_VKS = {"ctrl": 0x11, "alt": 0x12, "shift": 0x10}
ALL_MOD_VKS = (0x11, 0x12, 0x10)

_MOD_ALIASES = {
    "ctrl": "ctrl",
    "control": "ctrl",
    "alt": "alt",
    "shift": "shift",
}

_KEY_VKS = {
    **{chr(c): c - 32 for c in range(ord("a"), ord("z") + 1)},
    **{str(d): 0x30 + d for d in range(10)},
    **{f"f{i}": 0x6F + i for i in range(1, 13)},
    "caps_lock": 0x14,
    "tab": 0x09,
    "space": 0x20,
    "grave": 0xC0,
    "insert": 0x2D,
    "delete": 0x2E,
    "home": 0x24,
    "end": 0x23,
    "page_up": 0x21,
    "page_down": 0x22,
    "pause": 0x13,
    "xbutton1": 0x05,
    "xbutton2": 0x06,
    "mbutton": 0x04,
}

_KEY_ALIASES = {
    "capslock": "caps_lock",
    "pageup": "page_up",
    "pagedown": "page_down",
    "ins": "insert",
    "del": "delete",
    "tilde": "grave",
    "`": "grave",
    "~": "grave",
    "mouse4": "xbutton1",
    "mouse5": "xbutton2",
    "mouse3": "mbutton",
    "middle": "mbutton",
}

_LABELS = {
    "ctrl": "Ctrl",
    "alt": "Alt",
    "shift": "Shift",
    "caps_lock": "Caps Lock",
    "tab": "Tab",
    "space": "Space",
    "grave": "~",
    "insert": "Insert",
    "delete": "Delete",
    "home": "Home",
    "end": "End",
    "page_up": "Page Up",
    "page_down": "Page Down",
    "pause": "Pause",
    "xbutton1": "Mouse 4",
    "xbutton2": "Mouse 5",
    "mbutton": "Middle Mouse",
}

# Pure integer Qt constants so hotkeys.py has zero dependency on PySide6.
_QT_MOD_SHIFT = 0x02000000
_QT_MOD_CTRL = 0x04000000
_QT_MOD_ALT = 0x08000000

_QT_MOD_KEYS = {
    0x01000020: "shift",
    0x01000021: "ctrl",
    0x01000023: "alt",
}

_QT_KEY_MAP = {
    **{c: chr(c).lower() for c in range(0x41, 0x5B)},
    **{c: chr(c) for c in range(0x30, 0x3A)},
    **{0x01000030 + i: f"f{i + 1}" for i in range(12)},
    0x01000024: "caps_lock",
    0x01000001: "tab",
    0x01000002: "tab",       # Key_Backtab (Shift+Tab)
    0x20: "space",
    0x60: "grave",           # Key_QuoteLeft
    0x7E: "grave",           # Key_AsciiTilde (Shift+`)
    0x01000006: "insert",
    0x01000007: "delete",
    0x01000010: "home",
    0x01000011: "end",
    0x01000016: "page_up",
    0x01000017: "page_down",
    0x01000008: "pause",
}

_QT_MOUSE_MAP = {
    0x04: "mbutton",
    0x08: "xbutton1",
    0x10: "xbutton2",
}

_MOUSE_KEYS = frozenset(_QT_MOUSE_MAP.values())
VK_TO_KEY = {vk: name for name, vk in _KEY_VKS.items()}
_KEYBOARD_VK_TO_KEY = {vk: name for name, vk in _KEY_VKS.items() if name not in _MOUSE_KEYS}


@dataclass(frozen=True)
class HotkeySpec:
    """Parsed representation of a normalized hotkey string."""
    spec: str
    modifiers: frozenset
    vk: int | None
    is_bare_modifier: bool
    enabled: bool


def normalize_hotkey(spec: str) -> str:
    """Validates and normalizes a hotkey string to canonical lowercase form (ctrl+alt+shift+<key>)."""
    if not isinstance(spec, str):
        raise ValueError("hotkey must be a string")
    raw = spec.strip().lower()
    if raw in ("", "none", "off"):
        return "none"
    if raw in _MOD_ALIASES:
        return _MOD_ALIASES[raw]
    parts = [p.strip() for p in raw.split("+")]
    if any(not p for p in parts):
        raise ValueError(f"invalid hotkey: {spec!r}")
    mods = set()
    main_key = None
    for part in parts:
        part = _KEY_ALIASES.get(part, part)
        if part in _MOD_ALIASES:
            mods.add(_MOD_ALIASES[part])
        elif part in _KEY_VKS:
            if main_key is not None:
                raise ValueError(f"multiple main keys in hotkey: {spec!r}")
            main_key = part
        else:
            raise ValueError(f"unknown key {part!r} in hotkey {spec!r}")
    if main_key is None:
        if len(mods) == 1:
            return next(iter(mods))
        raise ValueError(f"modifier combination needs a main key: {spec!r}")
    ordered_mods = [m for m in MOD_ORDER if m in mods]
    return "+".join([*ordered_mods, main_key])


def parse_hotkey(spec: str) -> HotkeySpec:
    """Parses a hotkey string into a HotkeySpec."""
    norm = normalize_hotkey(spec)
    if norm == "none":
        return HotkeySpec(spec="none", modifiers=frozenset(), vk=None, is_bare_modifier=False, enabled=False)
    if norm in MOD_VKS:
        return HotkeySpec(spec=norm, modifiers=frozenset({MOD_VKS[norm]}), vk=None, is_bare_modifier=True, enabled=True)
    parts = norm.split("+")
    mods = frozenset(MOD_VKS[p] for p in parts[:-1])
    return HotkeySpec(spec=norm, modifiers=mods, vk=_KEY_VKS[parts[-1]], is_bare_modifier=False, enabled=True)


def format_hotkey(spec: str) -> str:
    """Human-readable hotkey label for the UI."""
    try:
        norm = normalize_hotkey(spec)
    except ValueError:
        return str(spec or "Off")
    if norm == "none":
        return "Off"
    parts = norm.split("+")
    out = []
    for p in parts:
        if p in _LABELS:
            out.append(_LABELS[p])
        elif len(p) == 1 or (p.startswith("f") and p[1:].isdigit()):
            out.append(p.upper())
        else:
            out.append(p.replace("_", " ").title())
    return " + ".join(out)


def _win_vk_down(vk: int) -> bool:
    return bool(ctypes.windll.user32.GetAsyncKeyState(vk) & 0x8000)


def is_hotkey_down(spec: HotkeySpec, is_vk_down=None) -> bool:
    """True when the exact hotkey (required modifiers, no extra modifiers, and main key) is pressed."""
    if not spec.enabled:
        return False
    check = is_vk_down or _win_vk_down
    if not all(bool(check(m)) == (m in spec.modifiers) for m in ALL_MOD_VKS):
        return False
    if spec.is_bare_modifier:
        return True
    return spec.vk is not None and bool(check(spec.vk))


def has_cancel_key_pressed(spec: HotkeySpec, cancel_vks, is_vk_down=None) -> bool:
    """True when a conflicting key is pressed (bare modifiers cancel on shortcuts; combos ignore their own keys)."""
    if not spec.enabled:
        return False
    check = is_vk_down or _win_vk_down
    if spec.is_bare_modifier:
        return any(bool(check(vk)) for vk in cancel_vks)
    ignored = set(spec.modifiers)
    if spec.vk is not None:
        ignored.add(spec.vk)
    return any(vk not in ignored and bool(check(vk)) for vk in cancel_vks)


def _mods_from_qt(modifiers: int) -> list[str]:
    mods = []
    if modifiers & _QT_MOD_CTRL:
        mods.append("ctrl")
    if modifiers & _QT_MOD_ALT:
        mods.append("alt")
    if modifiers & _QT_MOD_SHIFT:
        mods.append("shift")
    return mods


def _default_vk_from_scan(scan_code: int) -> int:
    """Resolves a Windows hardware scan code to a virtual-key code (0 when unavailable)."""
    if not scan_code or os.name != "nt":
        return 0
    try:
        return int(ctypes.windll.user32.MapVirtualKeyW(int(scan_code), 1))
    except Exception:  # noqa
        return 0


def qt_event_to_hotkey(key: int, modifiers: int, scan_code: int = 0, vk_from_scan=None) -> str | None:
    """Converts Qt key + modifier flags to a canonical hotkey string, or None if unsupported/incomplete."""
    if key in _QT_MOD_KEYS:
        mod_name = _QT_MOD_KEYS[key]
        mods = _mods_from_qt(modifiers)
        if not mods or mods == [mod_name]:
            return mod_name
        return None
    name = _QT_KEY_MAP.get(key)
    if name is None and scan_code:
        resolver = vk_from_scan or _default_vk_from_scan
        name = _KEYBOARD_VK_TO_KEY.get(resolver(int(scan_code)))
    if name is None:
        return None
    mods = _mods_from_qt(modifiers)
    return "+".join([*mods, name])


def qt_mouse_to_hotkey(button: int, modifiers: int) -> str | None:
    """Converts Qt mouse button + modifier flags to a canonical hotkey string, or None if unsupported."""
    name = _QT_MOUSE_MAP.get(button)
    if name is None:
        return None
    mods = _mods_from_qt(modifiers)
    return "+".join([*mods, name])
