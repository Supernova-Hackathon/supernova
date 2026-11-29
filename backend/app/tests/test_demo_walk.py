"""The video script of PLAN.md section 13, walked through the API (B5.4 pre-check, before C5.6).

Keyless, like the judges' run. Each shot is one step; the walk runs two times from a fresh shop,
as C5.6 asks ("the full path works two times with no help"). A failure here is a defect in the demo
path that Person C's walk would otherwise find later.
"""

import pytest

from app.ledger import repo

HERO = "Ramesh bhai ne 450 rupiya cash aapya ane 2 peti tel udhaar lidhu"


def turn(client, text, draft_id=None, **extra):
    r = client.post("/api/turn", json={"text": text, "draft_id": draft_id, **extra})
    assert r.status_code == 200, r.text
    return r.json()


@pytest.mark.parametrize("walk", [1, 2])
def test_video_script(client, walk):
    # 0:30–1:05 — the Ramesh sentence, spoken with noise → the confirm card
    card = turn(client, HERO, source="voice", stt_provider="browser", stt_confidence=0.86)
    assert card["action"] == "confirm"
    assert card["say"] == "Ramesh bhai, ₹450 cash jama, 2 peti tel udhaar, ₹3,700. Baaki ₹4,500 thase. Sahi chhe?"
    assert card["draft"]["parser"] == "rules"  # the card shows "Demo parser (no AI key)"

    # 1:05–1:25 — "haan" → Khata ₹1,250 → ₹4,500, Stock 20 → 18
    saved = turn(client, "haan", card["draft"]["draft_id"], source="voice")
    assert saved["action"] == "saved" and saved["say"] == "Save thai gayu. Ramesh bhai nu baaki ₹4,500."
    khata = {c["id"]: c for c in client.get("/api/customers").json()}
    stock = {p["id"]: p for p in client.get("/api/products").json()}
    assert khata["c_ramesh"]["balance_paise"] == 450000
    assert stock["p_oil"]["stock_base"] // stock["p_oil"]["pack_units"]["peti"] == 18

    # 1:25–1:50 — something missing → it asks; an unclear number → it asks, never guesses
    asked = turn(client, "Ramesh ne udhaar aapyu")
    assert asked["action"] == "ask" and asked["say"] == "Ramesh bhai ne kai item ane ketli quantity aapi?"
    turn(client, "rehva do", asked["draft"]["draft_id"])
    unclear = turn(client, "Mohan bhai e 450 ke 850 aapya")
    assert unclear["action"] == "ask" and unclear["say"] == "Tame ₹450 kidhu ke ₹850?"

    # 1:50–2:10 — "na, 850 hata" → only the amount changes
    fixed = turn(client, "na, 850 hata", unclear["draft"]["draft_id"])
    assert fixed["action"] == "confirm" and fixed["draft"]["lines"][0]["amount_paise"] == 85000
    assert fixed["draft"]["customer"]["id"] == "c_mohan" and fixed["draft"]["corrected"] is True
    assert turn(client, "haan", fixed["draft"]["draft_id"])["action"] == "saved"

    # 2:10–2:35 — "Aaj no total hisaab bataavo" → the spoken day summary, the same numbers as Report
    day = turn(client, "Aaj no total hisaab bataavo")
    assert day["action"] == "answer" and day["say"].startswith("Aaje ")
    report = client.get("/api/summary/today").json()
    summary = report.get("summary", report)
    assert day["answer"]["txn_count"] == summary["txn_count"] == 2
    assert day["answer"]["cash_paise"] == summary["cash_paise"] == 45000 + 85000

    # 2:35–2:50 — share the statement → a link and the WhatsApp text
    share = client.post("/api/share/c_ramesh")
    assert share.status_code == 200, share.text
    assert share.json()["whatsapp_url"].startswith("https://wa.me/")

    # 2:50–3:00 — Setup status: the AI parts say "key not set", nothing crashed
    status = client.get("/api/status").json()
    assert status["openai_key"] == "key not set" and status["llm"]["active"] == "rules"

    # The walk left the shop as the video shows it
    assert repo.get_customer("c_ramesh").balance_paise == 450000
    assert repo.get_customer("c_mohan").balance_paise == 60000 - 85000
