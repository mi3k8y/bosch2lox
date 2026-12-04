"""Decoding of heat pump fault notifications (/notifications entries).

errorcodes.json comes from the bosch-thermostat-client project (Apache License 2.0, see
THIRD_PARTY_NOTICES.md); errorcodes_cs.json holds Czech titles for the same codes.
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
CODES, TITLES_CS = {}, {}


def load():
    for name, target in (("errorcodes.json", CODES), ("errorcodes_cs.json", TITLES_CS)):
        try:
            with open(os.path.join(HERE, name), encoding="utf-8") as fh:
                target.clear()
                target.update(json.load(fh))
        except (OSError, ValueError):
            pass


def item_code(item):
    for key in ("ccd", "errorCode", "code"):
        try:
            return int(item.get(key))
        except (TypeError, ValueError):
            continue
    return 0


def clean(text):
    text = str(text or "").strip()
    return "" if text.lower() == "unknown" else text


def lookup(code):
    """Everything known about a numeric cause code."""
    entry = CODES.get(str(code)) or {}
    title_en = clean(entry.get("title"))
    return {
        "code": int(code) if str(code).lstrip("-").isdigit() else 0,
        "known": bool(entry),
        "title": TITLES_CS.get(str(code)) or title_en,
        "title_en": title_en,
        "description": clean(entry.get("description")),
        "level": clean(entry.get("level")),  # Customer / Installer
        "alternatives": [{"reason": clean(a.get("reason")), "action": clean(a.get("action"))}
                         for a in entry.get("alternatives") or [] if isinstance(a, dict)],
    }


def decode(item):
    code = item_code(item)
    out = lookup(code)
    display = str(item.get("dcd") or "")
    out["display"] = display
    out["label"] = "-".join(x for x in (display, str(code) if code else "") if x)
    out["time"] = str(item.get("t") or "")
    out["raw"] = item
    return out


def summary(decoded, limit=180):
    """One line for Loxone: 'A01-5246 <title>' (+N more)."""
    if not decoded:
        return "-"
    first = decoded[0]
    text = first["label"] + ((" " + first["title"]) if first["title"] else "")
    if len(decoded) > 1:
        text += " (+%d)" % (len(decoded) - 1)
    return text[:limit]
