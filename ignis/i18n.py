import json
import os
from functools import cache
from pathlib import Path

LOCALES = Path(__file__).with_name("locales")


@cache
def catalog(code):
    if not code or not code.replace("-", "").replace("_", "").isalnum():
        return {}
    try:
        data = json.loads((LOCALES / f"{code}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def languages():
    result = {"en": "English"}
    for path in sorted(LOCALES.glob("*.json")):
        code = path.stem
        name = catalog(code).get("_name")
        if code != "en" and isinstance(name, str):
            result[code] = name
    return result


def system_language():
    locale = next(
        (os.environ[key] for key in ("LC_ALL", "LC_MESSAGES", "LANG") if os.environ.get(key)),
        "en",
    )
    code = locale.split(".")[0].split("@")[0].replace("_", "-").lower()
    known = languages()
    return next((item for item in (code, code.split("-")[0]) if item in known), "en")


def current_language():
    try:
        from user_settings import user_settings

        language = user_settings.interface.language
    except Exception:
        language = "system"
    if language == "system":
        return system_language()
    return language if language in languages() else "en"


def tr(key, **values):
    english = catalog("en").get(key, key)
    text = catalog(current_language()).get(key)
    if not isinstance(text, str) or not text:
        text = english
    if not values:
        return text
    try:
        return text.format(**values)
    except (KeyError, ValueError, IndexError):
        return english.format(**values)
