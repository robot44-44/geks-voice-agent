"""Проверка защиты от зацикливания (без реальных кликов)."""
import actions
import agent
import brain

calls = [0]


def fake_decide(img, rules="", hint=""):
    calls[0] += 1
    return "fake", {"thought": "тест", "action": "key", "key": "enter", "x": 0, "y": 0, "text": ""}


def fake_execute(action, sx, sy):
    return "continue"


brain.decide_action = fake_decide
actions.execute = fake_execute
agent.say = lambda text, mic=None: None

agent.do_turn("")
print("ВЫЗОВОВ МОДЕЛИ:", calls[0], "(должно быть 3 — сработала защита от цикла)")
