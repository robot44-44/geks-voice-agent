"""Ответы голосом через edge-tts (русский голос, онлайн)."""
import asyncio
import os
import tempfile
import threading
import time

import edge_tts
import pygame

import config

pygame.mixer.init()
_busy = threading.Event()


def speak(text: str):
    text = " ".join(str(text).split())
    if not text:
        return
    _busy.set()
    path = None
    try:
        # Уникальный файл: Windows не даёт перезаписать mp3, который ещё
        # удерживает pygame.mixer. После проигрывания файл удаляется.
        path = os.path.join(
            tempfile.gettempdir(),
            f"geks_tts_{os.getpid()}_{int(time.time() * 1000)}.mp3",
        )
        asyncio.run(edge_tts.Communicate(text, config.TTS_VOICE).save(path))
        pygame.mixer.music.load(path)
        pygame.mixer.music.play()
        clock = pygame.time.Clock()
        while pygame.mixer.music.get_busy():
            clock.tick(20)
    except Exception as exc:  # голос — не критично, текстом тоже скажем
        print(f"[tts error] {exc}", flush=True)
    finally:
        try:
            pygame.mixer.music.stop()
        except Exception:
            pass
        if path:
            try:
                os.remove(path)
            except OSError:
                pass
        _busy.clear()


def is_speaking() -> bool:
    return _busy.is_set()
