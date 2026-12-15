"""Laufzeit-Probe: on_message reagiert auf @Bot-Rolle als Rolle und als Nutzer."""
from types import SimpleNamespace

import pytest

from bot.config import Config
from bot.main import baue_client

BOT_ID, ROLLE, NUTZER, SERVER = 1000000000000000001, 777, 2000000000000000002, 3000000000000000003


class FakeKanal:
    id = 5
    name = "test"

    def typing(self):
        class _T:
            async def __aenter__(s): return None
            async def __aexit__(s, *a): return None
        return _T()

    async def send(self, t):
        pass


def _nachricht(mentions, role_mentions, content):
    antworten = []
    bot_rolle = SimpleNamespace(id=ROLLE, tags=SimpleNamespace(bot_id=BOT_ID))
    andere = SimpleNamespace(id=1, tags=None)
    guild = SimpleNamespace(id=SERVER, me=SimpleNamespace(roles=[andere, bot_rolle]))

    async def reply(t, mention_author=False):
        antworten.append(t)

    async def add_reaction(e):
        antworten.append(e)

    msg = SimpleNamespace(
        author=SimpleNamespace(bot=False, id=NUTZER, display_name="Alex", roles=[]),
        mentions=[SimpleNamespace(id=i) for i in mentions],
        role_mentions=[SimpleNamespace(id=i) for i in role_mentions],
        content=content, channel=FakeKanal(), guild=guild, reply=reply, add_reaction=add_reaction)
    return msg, antworten


@pytest.fixture
def client():
    cfg = Config.from_env({"DISCORD_TOKEN": "t", "ERLAUBTE_NUTZER": str(NUTZER), "SERVER_ID": str(SERVER)})
    c = baue_client(cfg)
    c._connection.user = SimpleNamespace(id=BOT_ID)  # eingeloggter Bot simuliert
    return c


@pytest.mark.parametrize("mentions,roles,content", [
    ([], [ROLLE], f"<@&{ROLLE}> hallo"),       # @Bot-Rolle als Rolle
    ([BOT_ID], [], f"<@{BOT_ID}> hallo"),      # @ds-ki direkt
])
async def test_antwortet_bei_rolle_und_nutzer(client, mentions, roles, content):
    msg, antworten = _nachricht(mentions, roles, content)
    await client.on_message(msg)
    assert antworten, "Bot hat nicht reagiert"


async def test_ignoriert_fremde_rolle(client):
    msg, antworten = _nachricht([], [1], "<@&1> hallo")
    await client.on_message(msg)
    assert antworten == []


class FakeInteraction:
    def __init__(self, nutzer_id=NUTZER, guild_id=SERVER):
        self.user = SimpleNamespace(id=nutzer_id, display_name="Alex", roles=[])
        self.guild_id, self.channel_id = guild_id, 5
        self.command = SimpleNamespace(name="ki")
        self.gesendet, self.privat, self.deferred = [], [], False
        aussen = self

        class Antwort:
            async def defer(self, thinking=False):
                aussen.deferred = True

            async def send_message(self, t, ephemeral=False):
                (aussen.privat if ephemeral else aussen.gesendet).append(t)

        class Folge:
            async def send(self, t, allowed_mentions=None):
                aussen.gesendet.append(t)

        self.response, self.followup = Antwort(), Folge()


def test_slash_befehle_registriert(client):
    namen = {c.name for c in client.tree.get_commands()}
    assert {"ki", "reset"} <= namen


async def test_slash_ki_antwortet_mit_frage(client):
    inter = FakeInteraction()
    await client.tree.get_command("ki").callback(inter, frage="hallo")
    assert inter.deferred and inter.gesendet
    assert inter.gesendet[0].startswith("> hallo")


async def test_slash_fremder_nutzer_privat_abgelehnt(client):
    inter = FakeInteraction(nutzer_id=42)
    await client.tree.get_command("ki").callback(inter, frage="hallo")
    assert not inter.deferred and inter.gesendet == []
    assert "nicht nutzen" in inter.privat[0]


async def test_slash_reset(client):
    inter = FakeInteraction()
    await client.tree.get_command("reset").callback(inter)
    assert "geloescht" in inter.gesendet[0]
