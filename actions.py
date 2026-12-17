"""Скриншоты и безопасное выполнение действий над экраном."""
import time

import mss
import pyautogui
from PIL import Image

import config

pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.08


def screenshot() -> Image.Image:
    with mss.mss() as sct:
        monitor = sct.monitors[1]
        shot = sct.grab(monitor)
        return Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")


def screen_size():
    with mss.mss() as sct:
        m = sct.monitors[1]
        return m["width"], m["height"]


def _paste(text: str):
    """Ввод русского текста через буфер обмена."""
    import pyperclip

    pyperclip.copy(text)
    pyautogui.hotkey("ctrl", "v")


def execute(action: dict, scale_x: float, scale_y: float) -> str:
    """Возвращает 'done' или 'continue'."""
    kind = str(action.get("action", "")).lower().strip()
    if kind in ("done", "finish", "end", "ended", " concluding".strip()):
        return "done"

    if kind in ("click", "left", "клик"):
        x = max(0, min(screen_size()[0] - 1, int(float(action.get("x", 0)) * scale_x)))
        y = max(0, min(screen_size()[1] - 1, int(float(action.get("y", 0)) * scale_y)))
        pyautogui.click(x, y)

    elif kind in ("rightclick", "right_click"):
        x = int(float(action.get("x", 0)) * scale_x)
        y = int(float(action.get("y", 0)) * scale_y)
        pyautogui.rightClick(x, y)

    elif kind in ("type", "print", "ввод"):
        text = str(action.get("text", ""))[:200]
        if text:
            _paste(text)

    elif kind in ("key", "press", "клавиша"):
        key = str(action.get("key", "")).lower().strip()[:30]
        if key in config.BLOCKED_KEYS or "shutdown" in key:
            return "continue"
        if "+" in key:
            pyautogui.hotkey(*[k.strip() for k in key.split("+")])
        elif key:
            pyautogui.press(key)

    elif kind == "scroll":
        try:
            amount = int(action.get("amount", 0))
        except (TypeError, ValueError):
            amount = 0
        if amount:
            pyautogui.scroll(max(-30, min(30, amount)))

    elif kind in ("wait", "pause"):
        time.sleep(0.8)

    else:
        return "continue"

    time.sleep(config.ACTION_DELAY)
    return "continue"
