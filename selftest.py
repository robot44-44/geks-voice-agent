"""Быстрая проверка составных частей без запуска всего ассистента."""
import numpy as np

import actions
import agent
import audio
import config
import search
import voice_id

print("== устройства ввода ==")
print(audio.list_devices())

print("\n== скриншот ==")
img = actions.screenshot()
print("размер:", img.size)

print("\n== отпечаток голоса ==")
v = voice_id.embed(np.random.randn(config.SAMPLE_RATE).astype("float32") * 0.01)
print("размер вектора:", v.shape, "норма:", round(float(np.linalg.norm(v)), 3))

print("\n== разбор команд ==")
for phrase in [
    "Гекс, привет",
    "гекс подмени",
    "Гекс, посоветуй что делать",
    "Гекс, игра называется шахматы",
    "Гекс, стоп",
]:
    print(f"{phrase!r} -> {agent.parse_command(phrase)}")

print("\n== поиск правил ==")
try:
    rules = search.lookup_game("шахматы")
    print("получено символов:", len(rules))
except Exception as exc:
    print("поиск недоступен:", type(exc).__name__, exc)

print("\n== ALL DONE ==")
