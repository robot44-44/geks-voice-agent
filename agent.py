#!/usr/bin/env python3
"""Гекс — голосовой помощник для пошаговых стратегий.

Запуск:  .venv\\Scripts\\python.exe agent.py
Флаги:   --devices | --onboard | --once | --no-tray
"""
import queue
import re
import sys
import threading
import time
import traceback
from pathlib import Path

import pystray
from PIL import Image, ImageDraw

import actions
import audio
import brain
import config
import search
import speaker
import stt
import voice_id

log_path = config.LOGS_DIR / "agent.log"
current_game_file = config.ROOT / "current_game.txt"

# Обмен с графическим интерфейсом
events = queue.Queue()          # agent -> GUI: ("log"|"user"|"assistant"|"state", value)
ui_commands = queue.Queue()     # GUI -> agent: команды или текст
state = "idle"                 # idle | listening | thinking | acting | speaking


def set_state(value: str):
    global state
    state = value
    events.put(("state", value))


def log(msg: str):
    line = f"[{time.strftime('%H:%M:%S')}] {msg}"
    print(line, flush=True)
    events.put(("log", line))
    with log_path.open("a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def say(text: str, mic=None):
    if mic is not None:
        mic.set_enabled(False)
    text = str(text)
    events.put(("assistant", text))
    log("Гекс: " + text[:300])
    set_state("speaking")
    speaker.speak(text)
    set_state("idle")


def parse_ui(text: str):
    """Команды, пришедшие из кнопок/поля ввода GUI (без wake word)."""
    t = normalized(text)
    if re.search(r"\b(стоп|хватит|верни)\b", t):
        return ("stop", "")
    if re.search(r"\b(игра|называется|это)\b", t):
        name = re.sub(r"^(?:игра|называется|название|это)\s+", "", t).strip()
        if name:
            return ("learn", name)
    if re.search(r"\b(ходи|подмени|сделай ход|играй|давай)\b", t):
        return ("action", t)
    if re.search(r"\b(посоветуй|подскажи|совет|как лучше|что делать)\b", t):
        return ("advice", t)
    return ("chat", text)  # всё остальное — обычный разговор


def stop_requested() -> bool:
    return config.STOP_FLAG.exists()


def clear_stop():
    if config.STOP_FLAG.exists():
        config.STOP_FLAG.unlink()


def normalized(text: str) -> str:
    text = text.lower().replace("ё", "е")
    text = re.sub(r"[^a-zа-я0-9 ]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def current_game() -> str:
    return current_game_file.read_text(encoding="utf-8").strip() if current_game_file.exists() else ""


def remember_game(name: str):
    current_game_file.write_text(name, encoding="utf-8")


def parse_command(text: str):
    t = normalized(text)
    wake_at = -1
    for word in config.WAKE_WORDS:
        pos = t.find(word)
        if pos >= 0:
            # Берём самое длинное совпадение: «гекс» вместо «гек»
            wake_at = max(wake_at, pos + len(word))
    if wake_at < 0:
        return None
    cmd = t[wake_at:].strip(" ,.")

    if re.search(r"\b(стоп|хватит|выход|верни|останови)\b", cmd):
        return ("stop", "")
    if re.search(r"\b(игра|играется|называется|это)\b", cmd) and re.search(
        r"\b(игра|называется|это)\b", cmd
    ):
        name = cmd
        for _ in range(3):
            new = re.sub(r"^(?:игра|называется|название|это)\s+", "", name)
            if new == name:
                break
            name = new
        name = name.strip()
        if len(name) > 1:
            return ("learn", name)
    if re.search(
        r"\b(ходи|сходи|подмени|замени|сделай ход|играй|продолжай|давай|ход)\b", cmd
    ):
        return ("action", cmd)
    if re.search(
        r"\b(посоветуй|подскажи|совет|что делать|как лучше|как ходить|объясни|думаешь)\b",
        cmd,
    ):
        return ("advice", cmd)
    if re.search(r"\b(привет|здравствуй|как дела|ты тут)\b", cmd) or not cmd:
        return ("hello", "")
    return ("chat", cmd)


def do_turn(hint: str, mic=None):
    set_state("acting")
    rules = search.get_rules(current_game()) if current_game() else ""
    img = actions.screenshot()
    sent_size = brain.encode_image(img)[1]
    sx, sy = img.size[0] / sent_size[0], img.size[1] / sent_size[1]

    started = time.time()
    history = []
    clicked = False

    for step in range(config.MAX_ACTIONS_PER_TURN):
        if stop_requested():
            log("Ход прерван стоп-флагом")
            break
        if time.time() - started > config.MAX_TURN_SECONDS:
            log("Лимит времени хода исчерпан")
            break
        try:
            raw, decision = brain.decide_action(img, rules, hint if step == 0 else "")
        except Exception as exc:
            log(f"Ошибка модели: {type(exc).__name__}: {exc}")
            break

        log(f"шаг {step + 1}: {raw[:300]}")
        if decision is None:
            log("Модель вернула не JSON — повтор")
            continue

        kind = str(decision.get("action", "")).lower()
        signature = (
            kind,
            int(float(decision.get("x", 0) or 0)),
            int(float(decision.get("y", 0) or 0)),
            str(decision.get("text", ""))[:60],
            str(decision.get("key", "")),
        )
        history.append(signature)
        if len(history) >= 3 and history[-1] == history[-2] == history[-3]:
            log("Модель зациклилась — завершаю ход")
            break
        if kind in ("type", "print") and not clicked and not (
            "введ" in hint.lower() or "напиш" in hint.lower()
        ):
            log("Пропускаю ввод текста без предварительного клика")
            continue
        if kind == "click":
            clicked = True

        try:
            result = actions.execute(decision, sx, sy)
        except Exception as exc:
            log(f"Ошибка действия: {exc}")
            break
        if result == "done":
            log("Модель объявила конец хода")
            break
        time.sleep(0.25)
        if step % 3 == 2:
            img = actions.screenshot()

    say("Готово, твоя очередь.", mic)


def give_advice(question: str, mic=None):
    set_state("thinking")
    rules = search.get_rules(current_game()) if current_game() else ""
    try:
        answer = brain.advice(actions.screenshot(), rules, question)
    except Exception as exc:
        answer = f"Не смог посмотреть экран: {exc}"
    say(answer, mic)


QUICK_REPLIES = {
    "привет": "Привет. Я на связи — скажи, если понадобится ход или совет.",
    "здравствуй": "Здравствуй. Гекс слушает.",
    "как дела": "Всё в порядке, работаю локально и никуда не ухожу. А у тебя как?",
    "спасибо": "Пожалуйста. Рад помочь.",
    "молодец": "Стараюсь. Старайся и ты — тогда у нас получится командная работа.",
    "пока": "До связи. Позовёшь — вернусь.",
    "кто ты": "Я Гекс, локальный помощник по пошаговым стратегиям. Смотрю экран, советую и могу подменить в ходе.",
    "как тебя зовут": "Гекс. Коротко и запоминается.",
    "шутка": "Почему пешка пошла в бар? Она думала, что она ферзь.",
}


def chat_reply(message: str, mic=None):
    t = normalized(message)
    for key, answer in QUICK_REPLIES.items():
        if key in t:
            say(answer, mic)
            return
    set_state("thinking")
    try:
        answer = brain.chat(message)
    except Exception as exc:
        answer = f"Кажется, я немного задумался: {exc}"
    say(answer or "Я здесь.", mic)


def learn_game(name: str, mic=None):
    log(f"Ищу правила: {name}")
    say(f"Ищу правила игры {name}.", mic)
    try:
        text = search.lookup_game(name)
    except Exception as exc:
        text = f"(поиск не удался: {exc})"
    remember_game(name)
    say(f"Запомнил игру {name}. {text[:400]}", mic)


def onboard(mic):
    say("Привет, я Гекс. Скажи четыре короткие фразы, чтобы я запомнил твой голос.", mic)
    prompts = [
        "Гекс, запомни мой голос.",
        "Гекс, я здесь.",
        "Гекс, подмени меня в игре.",
        "Гекс, посоветуй ход.",
    ]
    samples = []
    for prompt in prompts:
        say(prompt, mic)
        mic.set_enabled(True)
        samples.append(mic.record_fixed(3.2))
    if voice_id.enroll(samples):
        say("Готово. Голос запомнен. Скажи: Гекс, привет.", mic)
    else:
        say("Не расслышал фразы. Запусти ещё раз: --onboard", mic)


def make_icon():
    img = Image.new("RGB", (64, 64), (24, 24, 28))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((2, 2, 61, 61), radius=14, fill=(60, 44, 90))
    d.text((20, 16), "Г", fill=(235, 225, 255))
    return img


def setup_tray(mic, on_exit):
    menu = pystray.Menu(
        pystray.MenuItem(
            "Микрофон",
            lambda: mic.set_enabled(not mic.enabled),
            checked=lambda item: mic.enabled,
        ),
        pystray.MenuItem("Статус", lambda: log(f"микрофон={'вкл' if mic.enabled else 'выкл'}")),
        pystray.MenuItem("Выход", on_exit),
    )
    icon = pystray.Icon("Гекс", make_icon(), "Гекс — голосовой помощник", menu)
    threading.Thread(target=icon.run, daemon=True).start()
    return icon


def main():
    args = sys.argv[1:]
    if "--devices" in args:
        print(audio.list_devices())
        return
    clear_stop()

    mic = audio.Mic()
    mic.start()
    icon = None
    if "--no-tray" not in args:
        icon = setup_tray(mic, lambda: config.STOP_FLAG.touch())

    if "--onboard" in args or not voice_id.has_profile():
        onboard(mic)

    if "--once" in args:
        log("Тестовый режим: один ход без микрофона")
        do_turn("")
        if icon:
            icon.stop()
        mic.stop()
        return

    say("Гекс на связи.", mic)

    while not stop_requested():
        # Команды из GUI имеют приоритет над микрофоном
        from_ui = False
        text = ""
        while not ui_commands.empty():
            item = ui_commands.get()
            if item == "mic_toggle":
                mic.set_enabled(not mic.enabled)
                events.put(("mic", mic.enabled))
                continue
            if item == "exit":
                config.STOP_FLAG.touch()
                break
            text = str(item)
            from_ui = True
            break

        if stop_requested():
            break

        if not from_ui:
            set_state("listening")
            mic.set_enabled(True)
            data = mic.utterance()
            if stop_requested():
                break
            if data is None:
                continue

            mic.set_enabled(False)
            set_state("thinking")
            text = stt.transcribe(data)
            if not text:
                continue
            events.put(("user", text))
            log(f"Распознано: {text}")

            if config.VOICE_CHECK and voice_id.has_profile() and not voice_id.verify(data):
                log("Посторонний голос — игнорирую")
                continue
        else:
            events.put(("user", text))

        command, payload = parse_command(text) or (parse_ui(text) if from_ui else (None, ""))
        if command is None:
            continue

        try:
            if command == "action":
                say("Принял, хожу.", mic)
                do_turn(payload, mic)
            elif command == "advice":
                give_advice(payload, mic)
            elif command == "learn":
                learn_game(payload, mic)
            elif command == "hello":
                say("Я здесь. Скажи: Гекс, подмени — и я сделаю ход.", mic)
            elif command == "chat":
                chat_reply(payload, mic)
            elif command == "stop":
                clear_stop()
                say("Возвращаю управление.", mic)
        except Exception:
            log("Ошибка обработки:\n" + traceback.format_exc())

    say("Выключаюсь.", mic)
    if icon:
        icon.stop()
    mic.stop()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
