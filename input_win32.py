"""Win32 mouse and keyboard input controller using ctypes SendInput."""

import ctypes
from ctypes import wintypes

user32 = ctypes.WinDLL("user32", use_last_error=True)

INPUT_MOUSE = 0
INPUT_KEYBOARD = 1

# Mouse event flags
MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
MOUSEEVENTF_MIDDLEDOWN = 0x0020
MOUSEEVENTF_MIDDLEUP = 0x0040
MOUSEEVENTF_WHEEL = 0x0800
MOUSEEVENTF_HWHEEL = 0x01000

# Keyboard event flags
KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004

WHEEL_DELTA = 120

# Virtual key codes for special keys
VK_MAP = {
    "Backspace": 0x08,
    "Tab": 0x09,
    "Enter": 0x0D,
    "Shift": 0x10,
    "Control": 0x11,
    "Alt": 0x12,
    "Escape": 0x1B,
    "Space": 0x20,
    "PageUp": 0x21,
    "PageDown": 0x22,
    "End": 0x23,
    "Home": 0x24,
    "ArrowLeft": 0x25,
    "ArrowUp": 0x26,
    "ArrowRight": 0x27,
    "ArrowDown": 0x28,
    "Delete": 0x2E,
    "Meta": 0x5B,  # Left Windows key
    "VolumeMute": 0xAD,
    "VolumeDown": 0xAE,
    "VolumeUp": 0xAF,
    "MediaNextTrack": 0xB0,
    "MediaPrevTrack": 0xB1,
    "MediaPlayPause": 0xB3,
}

EXTENDED_VKS = {
    0x21, 0x22, 0x23, 0x24,
    0x25, 0x26, 0x27, 0x28,
    0x2E, 0x5B,
}


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", wintypes.DWORD),
        ("wParamL", wintypes.WORD),
        ("wParamH", wintypes.WORD),
    ]


class _INPUT_UNION(ctypes.Union):
    _fields_ = [
        ("mi", MOUSEINPUT),
        ("ki", KEYBDINPUT),
        ("hi", HARDWAREINPUT),
    ]


class INPUT(ctypes.Structure):
    _fields_ = [
        ("type", wintypes.DWORD),
        ("union", _INPUT_UNION),
    ]


def _send_inputs(*inputs: INPUT) -> None:
    if not inputs:
        return
    arr = (INPUT * len(inputs))(*inputs)
    user32.SendInput(len(inputs), arr, ctypes.sizeof(INPUT))


def _mouse_input(dx: int = 0, dy: int = 0, data: int = 0, flags: int = 0) -> INPUT:
    inp = INPUT(type=INPUT_MOUSE)
    inp.union.mi = MOUSEINPUT(
        dx=dx,
        dy=dy,
        mouseData=data & 0xFFFFFFFF,
        dwFlags=flags,
        time=0,
        dwExtraInfo=0,
    )
    return inp


def _key_input(vk: int = 0, scan: int = 0, flags: int = 0) -> INPUT:
    inp = INPUT(type=INPUT_KEYBOARD)
    inp.union.ki = KEYBDINPUT(
        wVk=vk,
        wScan=scan,
        dwFlags=flags,
        time=0,
        dwExtraInfo=0,
    )
    return inp


def move_mouse(dx: int, dy: int) -> None:
    """Move the mouse cursor by relative pixel deltas."""
    if dx == 0 and dy == 0:
        return
    _send_inputs(_mouse_input(dx=int(dx), dy=int(dy), flags=MOUSEEVENTF_MOVE))


def mouse_button(button: str, action: str) -> None:
    """Press, release, or click a mouse button ('left', 'right', 'middle')."""
    flags_map = {
        "left": (MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP),
        "right": (MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP),
        "middle": (MOUSEEVENTF_MIDDLEDOWN, MOUSEEVENTF_MIDDLEUP),
    }
    pair = flags_map.get(button)
    if not pair:
        return
    down_flag, up_flag = pair
    if action == "down":
        _send_inputs(_mouse_input(flags=down_flag))
    elif action == "up":
        _send_inputs(_mouse_input(flags=up_flag))
    elif action == "click":
        _send_inputs(_mouse_input(flags=down_flag), _mouse_input(flags=up_flag))


def scroll_mouse(dx: int = 0, dy: int = 0) -> None:
    """Scroll vertically (dy) and/or horizontally (dx). Positive dy scrolls up."""
    inputs = []
    if dy:
        inputs.append(_mouse_input(data=int(dy), flags=MOUSEEVENTF_WHEEL))
    if dx:
        inputs.append(_mouse_input(data=int(dx), flags=MOUSEEVENTF_HWHEEL))
    _send_inputs(*inputs)


def send_text(text: str) -> None:
    """Type Unicode text using KEYEVENTF_UNICODE (supports UTF-16 surrogate pairs)."""
    if not text:
        return
    encoded = text.encode("utf-16-le")
    inputs = []
    for i in range(0, len(encoded), 2):
        code_unit = int.from_bytes(encoded[i : i + 2], "little")
        inputs.append(_key_input(vk=0, scan=code_unit, flags=KEYEVENTF_UNICODE))
        inputs.append(
            _key_input(vk=0, scan=code_unit, flags=KEYEVENTF_UNICODE | KEYEVENTF_KEYUP)
        )
    _send_inputs(*inputs)


def _resolve_vk(key_name: str) -> int | None:
    vk = VK_MAP.get(key_name)
    if vk is None and len(key_name) == 1:
        ch = key_name.upper()
        if "A" <= ch <= "Z" or "0" <= ch <= "9":
            vk = ord(ch)
    return vk


def key_down(key_name: str) -> None:
    """Press and hold a key."""
    vk = _resolve_vk(key_name)
    if vk is None:
        return
    ext = KEYEVENTF_EXTENDEDKEY if vk in EXTENDED_VKS else 0
    _send_inputs(_key_input(vk=vk, flags=ext))


def key_up(key_name: str) -> None:
    """Release a held key."""
    vk = _resolve_vk(key_name)
    if vk is None:
        return
    ext = KEYEVENTF_EXTENDEDKEY if vk in EXTENDED_VKS else 0
    _send_inputs(_key_input(vk=vk, flags=ext | KEYEVENTF_KEYUP))


def press_key(key_name: str, modifiers: list[str] | None = None) -> None:
    """Press and release a named key, optionally with modifiers (e.g. ['Control'])."""
    vk = _resolve_vk(key_name)
    if vk is None:
        return

    mod_vks = [VK_MAP[m] for m in (modifiers or []) if m in VK_MAP]
    inputs = []
    for mvk in mod_vks:
        ext = KEYEVENTF_EXTENDEDKEY if mvk in EXTENDED_VKS else 0
        inputs.append(_key_input(vk=mvk, flags=ext))

    ext = KEYEVENTF_EXTENDEDKEY if vk in EXTENDED_VKS else 0
    inputs.append(_key_input(vk=vk, flags=ext))
    inputs.append(_key_input(vk=vk, flags=ext | KEYEVENTF_KEYUP))

    for mvk in reversed(mod_vks):
        ext = KEYEVENTF_EXTENDEDKEY if mvk in EXTENDED_VKS else 0
        inputs.append(_key_input(vk=mvk, flags=ext | KEYEVENTF_KEYUP))

    _send_inputs(*inputs)
