#!/usr/bin/env bash
# Richtet den Bot auf dem VPS im eigenen Home-Ordner ein. Fasst nichts ausserhalb von ~/discord-ki-assistent an.
set -u
USER="${USER:-$(id -un)}"
G="\033[32m"; Y="\033[33m"; R="\033[31m"; N="\033[0m"
ok(){ printf "${G}[OK]${N} %s\n" "$1"; }; warn(){ printf "${Y}[HINWEIS]${N} %s\n" "$1"; }; err(){ printf "${R}[FEHLER]${N} %s\n" "$1"; exit 1; }
DIR="$HOME/discord-ki-assistent"
cd "$DIR" || err "Ordner $DIR fehlt"

echo "=== 1/5 Python pruefen ==="
if ! command -v python3 >/dev/null || ! python3 -c "import ensurepip" >/dev/null 2>&1; then
  if sudo -n true 2>/dev/null; then
    warn "python3-venv fehlt - installiere es (eigener Server, sudo ohne Passwort)"
    sudo apt-get update -qq && sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq python3 python3-venv python3-pip tmux >/dev/null || err "apt install fehlgeschlagen"
  else
    err "python3-venv fehlt - Admin muss einmal: sudo apt install python3 python3-venv"
  fi
fi
ok "$(python3 --version)"

echo "=== 2/5 Pakete installieren (ca. 1 Minute) ==="
[ -d .venv ] || python3 -m venv .venv
.venv/bin/pip install -q --upgrade pip && .venv/bin/pip install -q -r requirements-dev.txt || err "pip install fehlgeschlagen"
ok "Pakete da"

echo "=== 3/5 Tests ==="
.venv/bin/python -m pytest -q || err "Tests fehlgeschlagen - Ausgabe in den Chat kopieren"
ok "Tests gruen"

echo "=== 4/5 Geheimnisse (.env) ==="
if [ -f .env ] && grep -qE '^DISCORD_TOKEN=.+' .env; then
  ok ".env mit Token existiert schon - nicht ueberschrieben"
  STARTEN=1
else
  [ -f .env ] || cp .env.example .env
  chmod 600 .env
  warn ".env angelegt - DISCORD_TOKEN, LLM_API_KEY und ERLAUBTE_* eintragen, dann Skript erneut starten"
  STARTEN=0
fi

echo "=== 5/5 Dauerbetrieb starten ==="
if sudo -n true 2>/dev/null && [ "$(loginctl show-user "$USER" -p Linger --value 2>/dev/null)" != "yes" ]; then
  sudo loginctl enable-linger "$USER" && ok "Linger aktiviert (Dienst laeuft auch ohne Login)"
  sleep 2
fi
if systemctl --user status >/dev/null 2>&1 && [ "$(loginctl show-user "$USER" -p Linger --value 2>/dev/null)" = "yes" ]; then
  mkdir -p ~/.config/systemd/user && cp deploy/ki-assistent.service ~/.config/systemd/user/
  systemctl --user daemon-reload && systemctl --user enable ki-assistent.service
  if [ "$STARTEN" = 1 ]; then
    systemctl --user reset-failed ki-assistent.service 2>/dev/null
    systemctl --user restart ki-assistent.service; sleep 8
    if systemctl --user is-active --quiet ki-assistent.service; then
      ok "Laeuft als systemd-Dienst (startet nach Reboot automatisch)"
    else
      journalctl --user -u ki-assistent -n 25 --no-pager
      err "Dienst startet nicht - die Zeilen oben in den Chat kopieren"
    fi
  else
    ok "Dienst eingerichtet (Autostart an), startet nach dem Eintragen von Token/Key"
  fi
  echo "Logs: journalctl --user -u ki-assistent -f"
else
  warn "systemd-Benutzerdienst nicht moeglich (Linger aus) - nutze tmux + Autostart per crontab"
  command -v tmux >/dev/null || err "tmux fehlt - sudo apt install tmux"
  chmod +x deploy/dauerschleife.sh
  tmux has-session -t ki-assistent 2>/dev/null && tmux kill-session -t ki-assistent
  [ "$STARTEN" = 1 ] && tmux new -d -s ki-assistent "$DIR/deploy/dauerschleife.sh"
  ( crontab -l 2>/dev/null | grep -v 'ki-assistent' ; echo "@reboot tmux new -d -s ki-assistent $DIR/deploy/dauerschleife.sh" ) | crontab -
  sleep 8
  grep -q "Eingeloggt als" logs/bot.log 2>/dev/null && ok "Bot ist online (tmux-Sitzung ki-assistent, Autostart eingetragen)" || warn "Noch kein Login im Log - pruefen: tail -n 30 ~/discord-ki-assistent/logs/bot.log"
fi
printf "${G}Fertig. In Discord testen: @DeinBot hallo${N}\n"
