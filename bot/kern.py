"""Logik ohne Discord-Abhaengigkeit, damit sie testbar ist."""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Iterable

from .llm import LLMClient, LLMFehler
from .projekt import system_prompt
from .text import aufteilen
from .verlauf import Verlauf
from .zugriff import Cooldown, darf_nutzen
from .config import Config

log = logging.getLogger("ki-assistent")

RESET_BEFEHLE = {"reset", "vergiss", "neu", "!reset"}


@dataclass
class Ergebnis:
    teile: list[str]
    reaktion: str | None = None  # z. B. Emoji statt Text


class Kern:
    def __init__(self, cfg: Config, llm: LLMClient, verlauf: Verlauf | None = None,
                 cooldown: Cooldown | None = None):
        self.cfg = cfg
        self.llm = llm
        self.verlauf = verlauf or Verlauf(cfg.max_verlauf)
        self.cooldown = cooldown or Cooldown(cfg.cooldown_sekunden)

    async def bearbeiten(self, *, nutzer_id: int, nutzer_name: str, rollen_ids: Iterable[int],
                         kanal_id: int, server_id: int | None, text: str) -> Ergebnis | None:
        if self.cfg.server_id and server_id != self.cfg.server_id:
            return None
        if not darf_nutzen(nutzer_id, rollen_ids, self.cfg.erlaubte_nutzer, self.cfg.erlaubte_rollen):
            log.info("Abgelehnt: Nutzer %s in Kanal %s", nutzer_id, kanal_id)
            return Ergebnis([], reaktion="🔒")
        if text.strip().lower() in RESET_BEFEHLE:
            self.verlauf.leeren(kanal_id)
            return Ergebnis(["Verlauf in diesem Kanal geloescht."])
        if not text.strip():
            return Ergebnis(["Schreib mir was hinter die Erwaehnung."])
        rest = self.cooldown.versuchen(nutzer_id)
        if rest:
            return Ergebnis([], reaktion="⏳")

        nutzer_text = f"{nutzer_name}: {text}"
        nachrichten = [{"role": "system", "content": system_prompt(self.cfg.projekt_ordner)}]
        nachrichten += self.verlauf.holen(kanal_id)
        nachrichten.append({"role": "user", "content": nutzer_text})
        try:
            antwort = await self.llm.antwort(nachrichten)
        except LLMFehler as e:
            log.warning("LLM-Fehler: %s", e)
            return Ergebnis(["Das Modell antwortet gerade nicht. Versuch es gleich nochmal."])
        self.verlauf.hinzufuegen(kanal_id, "user", nutzer_text)
        self.verlauf.hinzufuegen(kanal_id, "assistant", antwort)
        return Ergebnis(aufteilen(antwort))
