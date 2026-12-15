#!/usr/bin/env bash
# Fallback ohne systemd: startet den Bot in einer Schleife neu, falls er abstuerzt.
cd "$HOME/discord-ki-assistent" || exit 1
mkdir -p logs
while true; do
  .venv/bin/python -m bot.main >> logs/bot.log 2>&1
  echo "$(date) Bot beendet, Neustart in 10 s" >> logs/bot.log
  sleep 10
done
