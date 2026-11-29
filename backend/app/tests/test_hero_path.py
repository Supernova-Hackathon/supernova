"""The typed hero path end to end, with no key (task B2.7). This is the Block 2 gate."""

from app.config import get_settings

HERO = "Ramesh bhai ne 450 rupiya cash aapya ane 2 peti tel udhaar lidhu"


def test_typed_hero_path_saves_4500_and_oil_18(client, monkeypatch):
    # 1. No key. (The autouse `clean_env` fixture unsets it too; this keeps the test honest alone.)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    get_settings.cache_clear()
    assert not get_settings().openai_key_set

    # 2. The Ramesh sentence, typed.
    first = client.post("/api/turn", json={"text": HERO, "source": "typed", "stt_provider": "typed"}).json()
    assert first["action"] == "confirm"
    draft_id = first["draft"]["draft_id"]

    # 3. "haan" with the draft id.
    saved = client.post("/api/turn", json={"text": "haan", "source": "typed", "draft_id": draft_id}).json()
    assert saved["action"] == "saved"

    # 4. Read the balance and the oil stock through the API.
    customers = {c["id"]: c for c in client.get("/api/customers").json()}
    products = {p["id"]: p for p in client.get("/api/products").json()}
    oil = products["p_oil"]
    assert customers["c_ramesh"]["balance_paise"] == 450000
    assert oil["stock_base"] // oil["pack_units"]["peti"] == 18

    entry = saved["entry"]
    assert entry["parser"] == "rules"
    assert entry["raw_text"] == HERO
    assert entry["confirm_text"] == "haan"
    assert entry["type"] == "mixed"
