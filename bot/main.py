"""Startpunkt: python -m bot.main"""
from __future__ import annotations

import logging

import discord
from discord import app_commands
from dotenv import load_dotenv

from .config import Config
from .kern import Kern
from .llm import LLMClient
from .text import aufteilen, erwaehnung_entfernen, ist_angesprochen
from .zugriff import darf_nutzen

log = logging.getLogger("ki-assistent")

# Bot darf niemanden anpingen, auch nicht @everyone oder Rollen.
KEINE_PINGS = discord.AllowedMentions.none()

REAKTION_TEXT = {"🔒": "Du darfst diesen Bot nicht nutzen.", "⏳": "Kurz warten, du warst gerade erst dran."}


def baue_client(cfg: Config) -> discord.Client:
    intents = discord.Intents.default()
    intents.message_content = True  # muss im Developer Portal aktiviert sein
    client = discord.Client(intents=intents, allowed_mentions=KEINE_PINGS)
    kern = Kern(cfg, LLMClient(cfg.llm_base_url, cfg.llm_api_key, cfg.llm_model,
                               max_tokens=cfg.max_antwort_tokens, temperatur=cfg.temperatur))

    tree = app_commands.CommandTree(client)
    client.tree = tree

    async def setup_hook():
        if cfg.server_id:  # nur auf diesem Server, dort sofort sichtbar (global dauert bis zu 1 Stunde)
            server = discord.Object(id=cfg.server_id)
            tree.copy_global_to(guild=server)
            befehle = await tree.sync(guild=server)
        else:
            befehle = await tree.sync()
        log.info("Slash-Befehle bereit: %s", ", ".join("/" + b.name for b in befehle))

    client.setup_hook = setup_hook

    async def slash(inter: discord.Interaction, text: str, frage_zeigen: bool):
        rollen = [r.id for r in getattr(inter.user, "roles", [])]
        if cfg.server_id and inter.guild_id != cfg.server_id:
            await inter.response.send_message("Dieser Bot ist auf einen anderen Server beschraenkt.", ephemeral=True)
            return
        if not darf_nutzen(inter.user.id, rollen, cfg.erlaubte_nutzer, cfg.erlaubte_rollen):
            await inter.response.send_message(REAKTION_TEXT["🔒"], ephemeral=True)
            return
        log.info("/%s von %s", inter.command.name if inter.command else "?", inter.user)
        await inter.response.defer(thinking=True)
        erg = await kern.bearbeiten(
            nutzer_id=inter.user.id, nutzer_name=inter.user.display_name, rollen_ids=rollen,
            kanal_id=inter.channel_id, server_id=inter.guild_id, text=text)
        if erg is None:
            erg_text = "Dieser Bot ist auf einen anderen Server beschraenkt."
        elif erg.reaktion and not erg.teile:
            erg_text = REAKTION_TEXT.get(erg.reaktion, erg.reaktion)
        else:
            erg_text = "\n".join(erg.teile)
        if frage_zeigen:
            erg_text = f"> {text[:300]}\n\n{erg_text}"
        for teil in aufteilen(erg_text) or ["(leere Antwort)"]:
            await inter.followup.send(teil, allowed_mentions=KEINE_PINGS)

    @tree.command(name="ki", description="Frag die KI")
    @app_commands.describe(frage="Deine Frage oder Aufgabe")
    async def ki(inter: discord.Interaction, frage: str):
        await slash(inter, frage, frage_zeigen=True)

    @tree.command(name="reset", description="Verlauf der KI in diesem Kanal loeschen")
    async def reset(inter: discord.Interaction):
        await slash(inter, "reset", frage_zeigen=False)

    @client.event
    async def on_ready():
        log.info("Eingeloggt als %s (%s)", client.user, client.user.id)

    @client.event
    async def on_message(msg: discord.Message):
        if msg.author.bot or client.user is None:
            return
        # Eigene Bot-Rolle(n): die von Discord verwaltete Bot-Rolle (tags.bot_id == Bot)
        bot_rollen = set()
        if msg.guild and msg.guild.me:
            bot_rollen = {r.id for r in msg.guild.me.roles
                          if r.tags is not None and r.tags.bot_id == client.user.id}
        if not ist_angesprochen(client.user.id, [u.id for u in msg.mentions],
                                [r.id for r in msg.role_mentions], bot_rollen):
            return
        log.info("Anfrage von %s in #%s", msg.author, getattr(msg.channel, "name", "?"))
        rollen = [r.id for r in getattr(msg.author, "roles", [])]
        text = erwaehnung_entfernen(msg.content, client.user.id, bot_rollen)
        async with msg.channel.typing():
            erg = await kern.bearbeiten(
                nutzer_id=msg.author.id, nutzer_name=msg.author.display_name, rollen_ids=rollen,
                kanal_id=msg.channel.id, server_id=msg.guild.id if msg.guild else None, text=text)
        if erg is None:
            return
        if erg.reaktion:
            try:
                await msg.add_reaction(erg.reaktion)
            except discord.HTTPException:
                pass
        for i, teil in enumerate(erg.teile):
            if i == 0:
                await msg.reply(teil, mention_author=False)
            else:
                await msg.channel.send(teil)

    return client


def main() -> None:
    load_dotenv()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    cfg = Config.from_env()
    if not cfg.erlaubte_nutzer and not cfg.erlaubte_rollen:
        log.warning("ERLAUBTE_NUTZER und ERLAUBTE_ROLLEN sind leer - der Bot antwortet niemandem.")
    baue_client(cfg).run(cfg.discord_token, log_handler=None)


if __name__ == "__main__":
    main()
