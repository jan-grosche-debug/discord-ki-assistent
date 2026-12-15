"""Wer darf den Bot ansprechen? Standard: niemand, bis IDs eingetragen sind."""
from __future__ import annotations

import time
from typing import Iterable


def darf_nutzen(
    nutzer_id: int,
    rollen_ids: Iterable[int],
    erlaubte_nutzer: frozenset[int],
    erlaubte_rollen: frozenset[int],
) -> bool:
    if nutzer_id in erlaubte_nutzer:
        return True
    return bool(erlaubte_rollen.intersection(rollen_ids))


class Cooldown:
    """Einfache Sperre pro Nutzer gegen Spam (und Kosten)."""

    def __init__(self, sekunden: float, uhr=time.monotonic):
        self.sekunden = sekunden
        self._uhr = uhr
        self._zuletzt: dict[int, float] = {}

    def versuchen(self, nutzer_id: int) -> float:
        """0 = darf jetzt; sonst Restsekunden."""
        jetzt = self._uhr()
        letzte = self._zuletzt.get(nutzer_id)
        if letzte is not None and jetzt - letzte < self.sekunden:
            return round(self.sekunden - (jetzt - letzte), 1)
        self._zuletzt[nutzer_id] = jetzt
        return 0.0
