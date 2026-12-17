"""Самопроверка и самонастройка при запуске у друга.

Ищет Ollama, поднимает сервер, при необходимости скачивает модель.
Всё хранится рядом с exe — лишние папки искать вручную не нужно.
"""
import json
import os
import shutil
import subprocess
import time
from pathlib import Path

import requests

import config

API = "http://127.0.0.1:11434"
MODEL = config.MODEL


def _ollama_paths():
    paths = []
    found = shutil.which("ollama")
    if found:
        paths.append(found)
    local = os.environ.get("LOCALAPPDATA", "")
    paths += [
        str(Path(local) / "Programs" / "Ollama" / "ollama.exe"),
        r"C:\Program Files\Ollama\ollama.exe",
        r"C:\Program Files (x86)\Ollama\ollama.exe",
    ]
    return [p for p in paths if p and Path(p).exists()]


def find_ollama():
    paths = _ollama_paths()
    return paths[0] if paths else None


def api_alive(timeout=2):
    try:
        requests.get(f"{API}/api/version", timeout=timeout)
        return True
    except Exception:
        return False


def has_model():
    try:
        data = requests.get(f"{API}/api/tags", timeout=5).json()
        return any(m.get("name", "").startswith(MODEL.split(":")[0]) for m in data.get("models", []))
    except Exception:
        return False


def start_server(exe=None, report=print):
    exe = exe or find_ollama()
    if not exe:
        report("Ollama не найден")
        return False
    env = os.environ.copy()
    env.update({
        "OLLAMA_MODELS": str(config.MODELS_DIR),
        "OLLAMA_LLM_LIBRARY": "cpu",
        "CUDA_VISIBLE_DEVICES": "-1",
    })
    try:
        subprocess.Popen(
            [exe, "serve"], env=env,
            creationflags=subprocess.CREATE_NO_WINDOW,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        for _ in range(40):
            if api_alive(1):
                report("Сервер Ollama запущен")
                return True
            time.sleep(0.5)
    except Exception as exc:
        report(f"Не удалось запустить Ollama: {exc}")
    return False


def install_ollama(report=print):
    """Пытается поставить Ollama через winget, иначе качает установщик."""
    report("Устанавливаю Ollama…")
    try:
        subprocess.run(
            ["winget", "install", "--id", "Ollama.Ollama", "-e",
             "--accept-source-agreements", "--accept-package-agreements", "--silent"],
            check=True, timeout=600,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
    except Exception as exc:
        report(f"winget не сработал ({exc}), качаю установщик напрямую")
        try:
            url = "https://ollama.com/download/OllamaSetup.exe"
            dest = Path(os.environ.get("TEMP", str(config.ROOT))) / "OllamaSetup.exe"
            with requests.get(url, stream=True, timeout=600) as r:
                r.raise_for_status()
                with dest.open("wb") as fh:
                    for chunk in r.iter_content(1024 * 1024):
                        if chunk:
                            fh.write(chunk)
            subprocess.run([str(dest), "/VERYSILENT"], check=True, timeout=900)
        except Exception as exc2:
            report(f"Установка не удалась: {exc2}")
            return False
    return find_ollama() is not None


def pull_model(report=print):
    """Качает модель, сообщая прогресс."""
    report(f"Скачиваю модель {MODEL} (~3.2 ГБ)…")
    try:
        with requests.post(
            f"{API}/api/pull",
            json={"name": MODEL, "stream": True},
            stream=True,
            timeout=(10, None),
        ) as resp:
            resp.raise_for_status()
            for line in resp.iter_lines(decode_unicode=True):
                if not line:
                    continue
                try:
                    data = json.loads(line)
                except Exception:
                    continue
                status = data.get("status", "")
                if "pulling" in status and data.get("total"):
                    pct = int(100 * data.get("completed", 0) / data["total"])
                    report(f"{status}: {pct}%")
                elif status:
                    report(status)
        report("Модель готова")
        return True
    except Exception as exc:
        report(f"Ошибка загрузки модели: {exc}")
        return False


def ensure_ready(report=print, ask=None):
    """Возвращает True, если всё готово к работе."""
    report(f"Папка данных: {config.ROOT}")

    exe = find_ollama()
    if not exe:
        if ask is None or ask(
            "Ollama не найден",
            "Для работы нужен Ollama. Скачать и установить его сейчас?",
        ):
            if not install_ollama(report):
                return False
            exe = find_ollama()
        else:
            return False

    if not api_alive():
        if not start_server(exe, report):
            return False

    if not has_model():
        if ask is None or ask(
            "Нужна модель",
            f"Скачать {MODEL} (~3.2 ГБ)? Это займёт несколько минут.",
        ):
            if not pull_model(report):
                return False
        else:
            return False

    report("Всё готово")
    return True
