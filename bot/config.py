"""Laedt die Einstellungen aus Umgebungsvariablen (.env)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


def _ids(raw: str | None) -> frozenset[int]:
    if not raw:
        return frozenset()
    out = set()
    for part in raw.replace(";", ",").split(","):
        part = part.strip()
        if part:
            out.add(int(part))
    return frozenset(out)


def _int(env: dict, key: str, default: int) -> int:
    val = env.get(key, "").strip()
    return int(val) if val else default


@dataclass(frozen=True)
class Config:
    discord_token: str
    llm_api_key: str
    llm_base_url: str
    llm_model: str
    erlaubte_nutzer: frozenset[int] = field(default_factory=frozenset)
    erlaubte_rollen: frozenset[int] = field(default_factory=frozenset)
    server_id: int | None = None
    max_verlauf: int = 20
    max_antwort_tokens: int = 1500
    cooldown_sekunden: int = 5
    temperatur: float = 0.7
    projekt_ordner: Path = Path("projekt")

    @classmethod
    def from_env(cls, env: dict | None = None) -> "Config":
        env = dict(os.environ if env is None else env)
        fehlend = [k for k in ("DISCORD_TOKEN",) if not env.get(k, "").strip()]
        if fehlend:
            raise ValueError(f"Fehlt in .env: {', '.join(fehlend)}")
        server = env.get("SERVER_ID", "").strip()
        return cls(
            discord_token=env["DISCORD_TOKEN"].strip(),
            llm_api_key=env.get("LLM_API_KEY", "").strip(),
            llm_base_url=env.get("LLM_BASE_URL", "https://api.openai.com/v1").strip().rstrip("/"),
            llm_model=env.get("LLM_MODEL", "gpt-4o-mini").strip(),
            erlaubte_nutzer=_ids(env.get("ERLAUBTE_NUTZER")),
            erlaubte_rollen=_ids(env.get("ERLAUBTE_ROLLEN")),
            server_id=int(server) if server else None,
            max_verlauf=_int(env, "MAX_VERLAUF", 20),
            max_antwort_tokens=_int(env, "MAX_ANTWORT_TOKENS", 1500),
            cooldown_sekunden=_int(env, "COOLDOWN_SEKUNDEN", 5),
            temperatur=float(env.get("TEMPERATUR", "0.7") or 0.7),
            projekt_ordner=Path(env.get("PROJEKT_ORDNER", "projekt") or "projekt"),
        )
