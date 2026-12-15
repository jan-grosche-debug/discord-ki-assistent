"""Liest den Projektordner: ANWEISUNG.md als System-Prompt, weitere Dateien als Wissen."""
from __future__ import annotations

from pathlib import Path

MAX_ZEICHEN = 40_000
STANDARD = "Du bist ein hilfreicher Assistent auf einem Discord-Server. Antworte auf Deutsch und knapp."


def system_prompt(ordner: Path) -> str:
    ordner = Path(ordner)
    anweisung = ordner / "ANWEISUNG.md"
    teile = [anweisung.read_text(encoding="utf-8").strip() if anweisung.is_file() else STANDARD]
    wissen = sorted(
        p for p in ordner.glob("wissen/**/*") if p.is_file() and p.suffix.lower() in (".md", ".txt")
    )
    for p in wissen:
        teile.append(f"\n\n## Wissen: {p.relative_to(ordner).as_posix()}\n{p.read_text(encoding='utf-8').strip()}")
    text = "".join(teile)
    if len(text) > MAX_ZEICHEN:
        text = text[:MAX_ZEICHEN] + "\n\n[... gekuerzt]"
    return text
