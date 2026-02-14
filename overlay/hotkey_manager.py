import keyboard
import threading


class HotkeyManager:
    """Global hotkeys for controlling the overlay."""

    def __init__(self):
        self._callbacks = {}
        self._registered = []

    def register(self, hotkey_str, callback):
        """Register a global hotkey."""
        self._callbacks[hotkey_str] = callback
        keyboard.add_hotkey(hotkey_str, callback, suppress=False)
        self._registered.append(hotkey_str)

    def unregister_all(self):
        """Remove all registered hotkeys."""
        for hk in self._registered:
            try:
                keyboard.remove_hotkey(hk)
            except (KeyError, ValueError):
                pass
        self._registered.clear()
        self._callbacks.clear()

    def cleanup(self):
        self.unregister_all()
