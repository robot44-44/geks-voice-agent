"""Ответы голосом через edge-tts (русский голос, онлайн)."""
import asyncio
import threading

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
    try:
        out = config.LOGS_DIR / "tts.mp3"
        asyncio.run(edge_tts.Communicate(text, config.TTS_VOICE).save(str(out)))
        pygame.mixer.music.load(str(out))
        pygame.mixer.music.play()
        clock = pygame.time.Clock()
        while pygame.mixer.music.get_busy():
            clock.tick(20)
    except Exception as exc:  # голос — не критично, текстом тоже скажем
        print(f"[tts error] {exc}", flush=True)
    finally:
        _busy.clear()


def is_speaking() -> bool:
    return _busy.is_set()
