"""Поиск правил игры через DuckDuckGo (без ключа) + локальный кэш."""
import re
import time

import requests

import config


def safe_name(name: str) -> str:
    name = re.sub(r'[<>:"/\\|?*]', "", name).strip().replace(" ", "_")
    return name[:80] or "game"


def path_for(name: str):
    return config.GAMES_DIR / f"{safe_name(name)}.md"


def get_rules(name: str) -> str:
    path = path_for(name)
    return path.read_text(encoding="utf-8") if path.exists() else ""


def save_rules(name: str, text: str):
    path_for(name).write_text(text.strip() + "\n", encoding="utf-8")


def _duckduckgo(query: str):
    from duckduckgo_search import DDGS

    with DDGS() as ddgs:
        results = list(ddgs.text(query, max_results=6))
    return "\n".join(
        f"- {r.get('title', '')}: {r.get('body', '')}" for r in results
    ).strip()


def _wikipedia(query: str):
    api = "https://ru.wikipedia.org/w/api.php"
    params = {
        "action": "query",
        "list": "search",
        "srsearch": query,
        "format": "json",
        "srlimit": 3,
    }
    data = requests.get(api, params=params, timeout=15).json()
    hits = data.get("query", {}).get("search", [])
    if not hits:
        return ""
    titles = "|".join(h["title"] for h in hits)
    detail = requests.get(
        api,
        params={
            "action": "query",
            "prop": "extracts",
            "exintro": 1,
            "explaintext": 1,
            "titles": titles,
            "format": "json",
        },
        timeout=15,
    ).json()
    return "\n".join(
        p.get("extract", "")[:1200] for p in detail["query"]["pages"].values()
    ).strip()


def lookup_game(name: str) -> str:
    query = f"{name} правила игры как играть ходы"
    parts = [f"# {name}", f"Запрос: {query}", f"Найдено: {time.strftime('%Y-%m-%d %H:%M')}"]
    for fn in (_duckduckgo, _wikipedia):
        try:
            found = fn(query)
            if found:
                parts.append(found[:6000])
                break
        except Exception as exc:
            parts.append(f"(источник недоступен: {type(exc).__name__})")
    text = "\n\n".join(parts)
    save_rules(name, text)
    return text
