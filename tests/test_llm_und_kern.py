"""Testet LLM-Client und Kern gegen einen echten lokalen HTTP-Server (Fake-API)."""
import pytest
from aiohttp import web

from bot.config import Config
from bot.kern import Kern
from bot.llm import LLMClient, LLMFehler


@pytest.fixture
async def fake_api():
    anfragen = []
    zustand = {"status": 200, "antwort": "Hallo zurueck"}

    async def handler(request):
        anfragen.append({"auth": request.headers.get("Authorization"), "body": await request.json()})
        if zustand["status"] != 200:
            return web.Response(status=zustand["status"], text="kaputt")
        return web.json_response({"choices": [{"message": {"role": "assistant", "content": zustand["antwort"]}}]})

    app = web.Application()
    app.router.add_post("/oai/v1/chat/completions", handler)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    port = site._server.sockets[0].getsockname()[1]
    yield f"http://127.0.0.1:{port}/oai/v1", anfragen, zustand
    await runner.cleanup()


async def test_llm_sendet_richtig(fake_api):
    url, anfragen, _ = fake_api
    c = LLMClient(url, "geheim", "test/modell", max_tokens=50, temperatur=0.3)
    assert await c.antwort([{"role": "user", "content": "hi"}]) == "Hallo zurueck"
    a = anfragen[0]
    assert a["auth"] == "Bearer geheim"
    assert a["body"]["model"] == "test/modell"
    assert a["body"]["max_tokens"] == 50
    assert a["body"]["messages"][-1]["content"] == "hi"


async def test_llm_fehler(fake_api):
    url, _, zustand = fake_api
    zustand["status"] = 401
    with pytest.raises(LLMFehler, match="401"):
        await LLMClient(url, "k", "m").antwort([])


async def test_llm_nicht_erreichbar():
    with pytest.raises(LLMFehler):
        await LLMClient("http://127.0.0.1:1/v1", "k", "m", timeout=2).antwort([])


def _kern(url, tmp_path, **extra):
    env = {"DISCORD_TOKEN": "t", "LLM_API_KEY": "k", "LLM_BASE_URL": url,
           "ERLAUBTE_NUTZER": "1", "ERLAUBTE_ROLLEN": "50", "COOLDOWN_SEKUNDEN": "0",
           "PROJEKT_ORDNER": str(tmp_path), **extra}
    (tmp_path / "ANWEISUNG.md").write_text("SYSTEM-TEST", encoding="utf-8")
    cfg = Config.from_env(env)
    return Kern(cfg, LLMClient(cfg.llm_base_url, cfg.llm_api_key, cfg.llm_model))


def _args(**kw):
    basis = dict(nutzer_id=1, nutzer_name="Alex", rollen_ids=[], kanal_id=10, server_id=None, text="hi")
    basis.update(kw)
    return basis


async def test_kern_antwort_und_verlauf(fake_api, tmp_path):
    url, anfragen, zustand = fake_api
    k = _kern(url, tmp_path)
    erg = await k.bearbeiten(**_args(text="Wie gehts?"))
    assert erg.teile == ["Hallo zurueck"]
    msgs = anfragen[0]["body"]["messages"]
    assert msgs[0] == {"role": "system", "content": "SYSTEM-TEST"}
    assert msgs[-1]["content"] == "Alex: Wie gehts?"
    zustand["antwort"] = "zweite"
    await k.bearbeiten(**_args(text="Und jetzt?"))
    msgs2 = anfragen[1]["body"]["messages"]
    assert [m["content"] for m in msgs2[1:]] == ["Alex: Wie gehts?", "Hallo zurueck", "Alex: Und jetzt?"]
    # anderer Kanal hat eigenen Verlauf
    await k.bearbeiten(**_args(kanal_id=11))
    assert len(anfragen[2]["body"]["messages"]) == 2


async def test_kern_zugriff_verweigert(fake_api, tmp_path):
    url, anfragen, _ = fake_api
    k = _kern(url, tmp_path)
    erg = await k.bearbeiten(**_args(nutzer_id=2))
    assert erg.teile == [] and erg.reaktion == "🔒"
    assert anfragen == []  # kein API-Aufruf, keine Kosten
    erg = await k.bearbeiten(**_args(nutzer_id=2, rollen_ids=[50]))
    assert erg.teile == ["Hallo zurueck"]


async def test_kern_falscher_server(fake_api, tmp_path):
    url, anfragen, _ = fake_api
    k = _kern(url, tmp_path, SERVER_ID="777")
    assert await k.bearbeiten(**_args(server_id=888)) is None
    assert anfragen == []


async def test_kern_reset_und_leer(fake_api, tmp_path):
    url, anfragen, _ = fake_api
    k = _kern(url, tmp_path)
    await k.bearbeiten(**_args())
    erg = await k.bearbeiten(**_args(text="reset"))
    assert "geloescht" in erg.teile[0]
    assert k.verlauf.holen(10) == []
    erg = await k.bearbeiten(**_args(text="  "))
    assert len(anfragen) == 1 and erg.teile


async def test_kern_cooldown(fake_api, tmp_path):
    url, anfragen, _ = fake_api
    k = _kern(url, tmp_path, COOLDOWN_SEKUNDEN="60")
    await k.bearbeiten(**_args())
    erg = await k.bearbeiten(**_args())
    assert erg.reaktion == "⏳" and len(anfragen) == 1


async def test_kern_llm_fehler_wird_freundlich(fake_api, tmp_path):
    url, _, zustand = fake_api
    zustand["status"] = 500
    k = _kern(url, tmp_path)
    erg = await k.bearbeiten(**_args())
    assert "antwortet gerade nicht" in erg.teile[0]
    assert k.verlauf.holen(10) == []  # fehlgeschlagene Runde nicht im Verlauf


def test_discord_client_baut(tmp_path):
    from bot.main import KEINE_PINGS, baue_client
    cfg = Config.from_env({"DISCORD_TOKEN": "t", "LLM_API_KEY": "k"})
    c = baue_client(cfg)
    assert c.intents.message_content is True
    assert KEINE_PINGS.everyone is False and KEINE_PINGS.roles is False


async def test_llm_ohne_key_ruft_api_nicht_auf():
    from bot.llm import LLMClient, LLMFehler
    c = LLMClient("http://127.0.0.1:9", "", "m")
    with pytest.raises(LLMFehler, match="LLM_API_KEY"):
        await c.antwort([{"role": "user", "content": "hi"}])
