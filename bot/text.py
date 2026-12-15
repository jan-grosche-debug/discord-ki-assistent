"""Hilfsfunktionen fuer Discord-Text."""
from __future__ import annotations

import re

DISCORD_LIMIT = 2000


def erwaehnung_entfernen(text: str, bot_id: int, rollen_ids: frozenset[int] | set[int] = frozenset()) -> str:
    text = re.sub(rf"<@!?{bot_id}>", "", text)
    for rid in rollen_ids:
        text = text.replace(f"<@&{rid}>", "")
    return text.strip()


def ist_angesprochen(bot_id: int, erwaehnte_nutzer: list[int], erwaehnte_rollen: list[int],
                     bot_rollen: set[int] | frozenset[int]) -> bool:
    """Bot direkt erwaehnt (@Bot) ODER seine eigene Bot-Rolle erwaehnt (@Bot-Rolle).

    Discord schlaegt beim Tippen des Bot-Namens oft die gleichnamige Bot-Rolle vor;
    das ist eine Rollen-Erwaehnung, keine Nutzer-Erwaehnung.
    """
    return bot_id in erwaehnte_nutzer or any(r in bot_rollen for r in erwaehnte_rollen)


def aufteilen(text: str, limit: int = DISCORD_LIMIT) -> list[str]:
    """Teilt langen Text in Stuecke <= limit, bevorzugt an Zeilenumbruechen."""
    if not text:
        return []
    teile = []
    while len(text) > limit:
        schnitt = text.rfind("\n", 0, limit)
        if schnitt <= 0:
            schnitt = text.rfind(" ", 0, limit)
        if schnitt <= 0:
            schnitt = limit
        teile.append(text[:schnitt])
        text = text[schnitt:].lstrip("\n")
    if text:
        teile.append(text)
    return teile
