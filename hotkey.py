import sys
import time
import ctypes
from PyQt6.QtCore import QAbstractNativeEventFilter, QObject, pyqtSignal

WM_HOTKEY = 0x0312
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
VK_SPACE = 0x20
VK_S = 0x53

HOTKEY_LAUNCHER_ID = 1001   # Alt + Space
HOTKEY_SELECTION_ID = 1002  # Ctrl + Alt + S


class _WinMsg(ctypes.Structure):
    _fields_ = [
        ("hwnd", ctypes.c_void_p),
        ("message", ctypes.c_uint),
        ("wParam", ctypes.c_size_t),
        ("lParam", ctypes.c_ssize_t),
        ("time", ctypes.c_uint),
        ("pt_x", ctypes.c_long),
        ("pt_y", ctypes.c_long),
    ]


class GlobalHotkeyFilter(QAbstractNativeEventFilter, QObject):
    launcher_triggered = pyqtSignal()
    selection_triggered = pyqtSignal()

    def __init__(self):
        QAbstractNativeEventFilter.__init__(self)
        QObject.__init__(self)
        self._registered = False

    def register(self) -> bool:
        if sys.platform != "win32":
            return False
        user32 = ctypes.windll.user32
        ok1 = bool(user32.RegisterHotKey(None, HOTKEY_LAUNCHER_ID, MOD_ALT, VK_SPACE))
        ok2 = bool(user32.RegisterHotKey(None, HOTKEY_SELECTION_ID, MOD_CONTROL | MOD_ALT, VK_S))
        self._registered = ok1 or ok2
        return self._registered

    def unregister(self) -> None:
        if sys.platform == "win32" and self._registered:
            user32 = ctypes.windll.user32
            user32.UnregisterHotKey(None, HOTKEY_LAUNCHER_ID)
            user32.UnregisterHotKey(None, HOTKEY_SELECTION_ID)
            self._registered = False

    def nativeEventFilter(self, eventType, message):
        if sys.platform == "win32" and eventType in (b"windows_generic_MSG", b"windows_dispatcher_MSG"):
            try:
                msg = _WinMsg.from_address(int(message))
                if msg.message == WM_HOTKEY:
                    if msg.wParam == HOTKEY_LAUNCHER_ID:
                        self.launcher_triggered.emit()
                        return True, 0
                    if msg.wParam == HOTKEY_SELECTION_ID:
                        self.selection_triggered.emit()
                        return True, 0
            except Exception:
                pass
        return False, 0


def grab_selected_text_windows(clipboard) -> str:
    """يلتقط النص المحدد من أي نافذة نشطة في الويندوز عبر إرسال Ctrl+C بهدوء."""
    if sys.platform != "win32":
        return clipboard.text() or ""
    old_text = clipboard.text() or ""
    try:
        user32 = ctypes.windll.user32
        VK_CONTROL = 0x11
        VK_C = 0x43
        KEYEVENTF_KEYUP = 0x0002
        # Release Alt if still held
        user32.keybd_event(0x12, 0, KEYEVENTF_KEYUP, 0)
        time.sleep(0.05)
        user32.keybd_event(VK_CONTROL, 0, 0, 0)
        user32.keybd_event(VK_C, 0, 0, 0)
        time.sleep(0.05)
        user32.keybd_event(VK_C, 0, KEYEVENTF_KEYUP, 0)
        user32.keybd_event(VK_CONTROL, 0, KEYEVENTF_KEYUP, 0)
        time.sleep(0.12)
        new_text = clipboard.text() or ""
        return new_text.strip() or old_text.strip()
    except Exception:
        return old_text.strip()
