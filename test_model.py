"""Проверка связи с Ollama: один текстовый и один визуальный запрос."""
import brain

print("== текстовый запрос ==")
try:
    answer = brain.generate("Ответь одним словом: ты готов?")
    print("ОТВЕТ:", answer[:300])
except Exception as exc:
    print("ОШИБКА:", type(exc).__name__, exc)

print("\n== визуальный запрос ==")
try:
    import actions

    img = actions.screenshot()
    raw, decision = brain.decide_action(img, "", "Проверка: просто скажи, что видишь.")
    print("MODELS:", raw[:500])
    print("JSON:", decision)
except Exception as exc:
    print("ОШИБКА:", type(exc).__name__, exc)
