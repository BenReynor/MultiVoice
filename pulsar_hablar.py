"""Optional push-to-talk key injection, loaded only when needed."""
import logging
import os
import sys


def disponible():
    if sys.platform.startswith("win"):
        return True
    if sys.platform.startswith("linux"):
        return (os.environ.get("XDG_SESSION_TYPE", "").lower() != "wayland"
                and not os.environ.get("WAYLAND_DISPLAY"))
    return False


def tecla_tk(event):
    """Store printable characters or a portable pynput Key name."""
    name = event.keysym
    aliases = {"Control_L": "ctrl_l", "Control_R": "ctrl_r", "Shift_L": "shift_l",
               "Shift_R": "shift_r", "Alt_L": "alt_l", "Alt_R": "alt_r",
               "Super_L": "cmd_l", "Super_R": "cmd_r", "space": "space",
               "Return": "enter", "Escape": "esc", "Prior": "page_up",
               "Next": "page_down", "BackSpace": "backspace", "Delete": "delete"}
    if name in aliases:
        return aliases[name]
    if len(event.char) == 1 and event.char.isprintable():
        return event.char.lower()
    return name.lower()


class PulsarHablar:
    def __init__(self, keyboard_factory=None):
        self._factory = keyboard_factory
        self.keyboard = None
        self.key = None

    def press(self, key):
        if not key or not disponible():
            return False
        if self.key is not None:
            return False
        if self._factory:
            keyboard, actual = self._factory(key)
        else:
            from pynput import keyboard as pynput_keyboard
            keyboard = pynput_keyboard.Controller()
            actual = getattr(pynput_keyboard.Key, key, None) if len(key) > 1 else key
            if actual is None:
                raise ValueError("Unsupported push-to-talk key: " + key)
        self.keyboard, self.key = keyboard, actual
        try:
            keyboard.press(actual)
        except BaseException:
            self.release()
            raise
        return True

    def release(self):
        if self.key is not None:
            keyboard, key = self.keyboard, self.key
            for attempt in range(2):
                try:
                    keyboard.release(key)
                except Exception:
                    logging.exception("Push-to-talk key release failed (attempt %s)", attempt + 1)
                else:
                    self.keyboard = self.key = None
                    return True
            # Retain the key so a later cleanup can retry it.
            return False
        return True
