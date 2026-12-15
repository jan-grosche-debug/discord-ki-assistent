"""Gespraechsverlauf pro Kanal (im Speicher, begrenzt)."""
from __future__ import annotations

from collections import defaultdict, deque


class Verlauf:
    def __init__(self, max_nachrichten: int = 20):
        self.max = max_nachrichten
        self._daten: dict[int, deque] = defaultdict(lambda: deque(maxlen=self.max))

    def hinzufuegen(self, kanal_id: int, rolle: str, inhalt: str) -> None:
        if rolle not in ("user", "assistant"):
            raise ValueError(f"Unbekannte Rolle: {rolle}")
        self._daten[kanal_id].append({"role": rolle, "content": inhalt})

    def holen(self, kanal_id: int) -> list[dict]:
        return list(self._daten.get(kanal_id, ()))

    def leeren(self, kanal_id: int) -> None:
        self._daten.pop(kanal_id, None)
