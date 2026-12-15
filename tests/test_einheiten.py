import pytest

from bot.config import Config
from bot.projekt import STANDARD, system_prompt
from bot.text import aufteilen, erwaehnung_entfernen, ist_angesprochen
from bot.verlauf import Verlauf
from bot.zugriff import Cooldown, darf_nutzen

BASIS = {"DISCORD_TOKEN": "t", "LLM_API_KEY": "k"}


def test_config_pflichtfelder():
    with pytest.raises(ValueError, match="DISCORD_TOKEN"):
        Config.from_env({"LLM_API_KEY": "k"})


def test_config_ohne_api_key_startet():
    c = Config.from_env({"DISCORD_TOKEN": "t"})
    assert c.llm_api_key == ""


def test_config_ids_und_defaults():
    c = Config.from_env({**BASIS, "ERLAUBTE_NUTZER": "1, 2;3", "SERVER_ID": "99"})
    assert c.erlaubte_nutzer == {1, 2, 3}
    assert c.erlaubte_rollen == frozenset()
    assert c.server_id == 99
    assert c.llm_base_url == "https://api.openai.com/v1"
    assert c.max_verlauf == 20


def test_zugriff_standard_ist_niemand():
    assert not darf_nutzen(1, [5], frozenset(), frozenset())


def test_zugriff_nutzer_oder_rolle():
    assert darf_nutzen(1, [], frozenset({1}), frozenset())
    assert darf_nutzen(2, [7, 8], frozenset({1}), frozenset({8}))
    assert not darf_nutzen(2, [7], frozenset({1}), frozenset({8}))


def test_cooldown():
    t = [100.0]
    cd = Cooldown(5, uhr=lambda: t[0])
    assert cd.versuchen(1) == 0
    t[0] = 102
    assert cd.versuchen(1) == 3.0
    assert cd.versuchen(2) == 0  # anderer Nutzer unabhaengig
    t[0] = 105.1
    assert cd.versuchen(1) == 0


def test_verlauf_begrenzt_und_pro_kanal():
    v = Verlauf(3)
    for i in range(5):
        v.hinzufuegen(1, "user", str(i))
    assert [m["content"] for m in v.holen(1)] == ["2", "3", "4"]
    assert v.holen(2) == []
    v.leeren(1)
    assert v.holen(1) == []
    with pytest.raises(ValueError):
        v.hinzufuegen(1, "system", "x")


def test_erwaehnung_entfernen():
    assert erwaehnung_entfernen("<@123> hallo <@!123>", 123) == "hallo"
    assert erwaehnung_entfernen("<@456> hi", 123) == "<@456> hi"


def test_aufteilen():
    assert aufteilen("") == []
    assert aufteilen("kurz") == ["kurz"]
    text = ("a" * 1500 + "\n") * 3
    teile = aufteilen(text)
    assert all(len(t) <= 2000 for t in teile)
    assert "".join(teile).replace("\n", "") == "a" * 4500
    assert all(len(t) <= 10 for t in aufteilen("x" * 35, limit=10))


def test_system_prompt(tmp_path):
    assert system_prompt(tmp_path) == STANDARD
    (tmp_path / "ANWEISUNG.md").write_text("Sei nett.", encoding="utf-8")
    (tmp_path / "wissen").mkdir()
    (tmp_path / "wissen" / "regeln.md").write_text("Keine Werbung.", encoding="utf-8")
    (tmp_path / "wissen" / "bild.png").write_bytes(b"\x89PNG")
    p = system_prompt(tmp_path)
    assert p.startswith("Sei nett.")
    assert "Keine Werbung." in p and "wissen/regeln.md" in p
    assert "PNG" not in p


def test_erwaehnung_der_bot_rolle_wird_entfernt():
    assert erwaehnung_entfernen("<@&77> hallo", 123, {77}) == "hallo"
    assert erwaehnung_entfernen("<@&88> hallo", 123, {77}) == "<@&88> hallo"


def test_ist_angesprochen_nutzer_oder_bot_rolle():
    assert ist_angesprochen(1, [1], [], set())
    assert ist_angesprochen(1, [], [77], {77})          # @Bot-Rolle als Rolle
    assert not ist_angesprochen(1, [], [88], {77})      # fremde Rolle
    assert not ist_angesprochen(1, [2], [], {77})       # anderer Nutzer
