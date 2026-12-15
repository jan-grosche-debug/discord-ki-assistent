"""Aufruf eines OpenAI-kompatiblen Chat-Endpunkts (OpenAI, OpenRouter, lokale Server u. a.)."""
from __future__ import annotations

import aiohttp


class LLMFehler(Exception):
    pass


class LLMClient:
    def __init__(self, base_url: str, api_key: str, model: str, *, max_tokens: int = 1500,
                 temperatur: float = 0.7, timeout: float = 120):
        self.url = base_url.rstrip("/") + "/chat/completions"
        self._key = api_key
        self.model = model
        self.max_tokens = max_tokens
        self.temperatur = temperatur
        self._timeout = aiohttp.ClientTimeout(total=timeout)

    async def antwort(self, nachrichten: list[dict], session: aiohttp.ClientSession | None = None) -> str:
        if not self._key:
            raise LLMFehler("LLM_API_KEY fehlt in .env")
        eigene = session is None
        session = session or aiohttp.ClientSession(timeout=self._timeout)
        try:
            async with session.post(
                self.url,
                headers={"Authorization": f"Bearer {self._key}"},
                json={
                    "model": self.model,
                    "messages": nachrichten,
                    "max_tokens": self.max_tokens,
                    "temperature": self.temperatur,
                },
            ) as r:
                if r.status != 200:
                    text = (await r.text())[:300]
                    raise LLMFehler(f"HTTP {r.status}: {text}")
                daten = await r.json()
        except aiohttp.ClientError as e:
            raise LLMFehler(f"Verbindung fehlgeschlagen: {e}") from e
        finally:
            if eigene:
                await session.close()
        try:
            inhalt = daten["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as e:
            raise LLMFehler(f"Unerwartete Antwort: {str(daten)[:300]}") from e
        return (inhalt or "").strip() or "(leere Antwort)"
