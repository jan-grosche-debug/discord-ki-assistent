# discord-ki-assistent

Ein KI-Assistent für Discord-Server, der jede **OpenAI-kompatible Chat-API** nutzen kann (OpenAI, OpenRouter, lokale Modelle u. a.). Gebaut für eine private Community, hier als bereinigte öffentliche Version.

[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)](#)
![Tests](https://img.shields.io/badge/tests-30%20passing-2E7D32)

## Was er kann
- Slash-Befehle `/ki frage:…` und `/reset`, außerdem Antwort auf @-Erwähnung des Bots oder seiner Bot-Rolle
- Verlauf pro Kanal (Standard: letzte 20 Nachrichten, nur im Arbeitsspeicher), lange Antworten werden auf mehrere Nachrichten verteilt
- **Projektwissen**: `projekt/ANWEISUNG.md` ist der System-Prompt, alle `.md`/`.txt` in `projekt/wissen/` werden als Hintergrundwissen mitgeschickt

## Sicher und kostenbewusst
- **Zugriff nur für freigegebene Nutzer- oder Rollen-IDs.** Ist nichts eingetragen, antwortet der Bot niemandem. Andere bekommen ein 🔒, es entstehen keine API-Kosten
- Cooldown pro Nutzer, Token-Grenze pro Antwort, optional auf einen einzigen Server beschränkt
- Der Bot pingt nie jemanden (`AllowedMentions.none()`, kein @everyone)
- Geheimnisse nur in `.env` (in `.gitignore`, Rechte 600)

## Aufbau
```
bot/
  main.py     Discord-Anbindung (Slash-Befehle, Erwähnungen)
  kern.py     Logik ohne Discord-Abhängigkeit: Zugriff, Cooldown, Verlauf, LLM-Aufruf
  llm.py      Client für OpenAI-kompatible /chat/completions
  config.py   Einstellungen aus .env
  zugriff.py  Rechte + Cooldown · verlauf.py  Kanal-Verlauf · text.py  Erwähnungen, Aufteilen · projekt.py  System-Prompt + Wissen
tests/        30 Tests, u. a. gegen eine lokale Fake-API und eine Laufzeit-Probe von on_message
deploy/       Installations-Skript, systemd-Benutzerdienst, Fallback mit tmux
```

## Starten
```bash
cp .env.example .env        # DISCORD_TOKEN, LLM_API_KEY, LLM_BASE_URL, LLM_MODEL, ERLAUBTE_* eintragen
python -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m bot.main
```
Im Discord Developer Portal muss unter *Bot* der **Message Content Intent** an sein. Nötige Rechte: View Channels, Send Messages, Send Messages in Threads, Embed Links, Attach Files, Read Message History, Add Reactions.

## Dauerbetrieb auf einem Linux-Server
```bash
git clone https://github.com/jan-grosche-debug/discord-ki-assistent ~/discord-ki-assistent
bash ~/discord-ki-assistent/deploy/installieren.sh
```
Das Skript prüft Python, installiert die Pakete in `.venv`, lässt die Tests laufen und startet den Bot als systemd-Benutzerdienst (Fallback: tmux + `@reboot`-crontab).

| Was | Befehl |
|---|---|
| Logs | `journalctl --user -u ki-assistent -f` |
| Neustart | `systemctl --user restart ki-assistent` |
| Update | `git pull` und neu starten |

## Tests
```bash
python -m venv .venv && .venv/bin/pip install -r requirements-dev.txt && .venv/bin/python -m pytest -q
```
Die Tests laufen gegen eine lokale Fake-API, ohne Key und ohne Kosten.
