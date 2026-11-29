"""A2.3: POST /api/commit."""

from app.ledger import repo


def test_hero_commit_returns_the_stored_values(client, hero_draft):
    repo.put_draft(hero_draft)
    res = client.post("/api/commit", json={"draft_id": "d_8f2c", "confirm_text": "haan", "source": "voice"})
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["customer"]["balance_paise"] == 450000
    assert body["products"][0]["id"] == "p_oil" and body["products"][0]["stock_base"] == 270000
    assert body["entry"]["confirm_text"] == "haan" and body["entry"]["source"] == "voice"


def test_missing_field_gives_409_missing_fields(client, hero_draft):
    repo.put_draft(hero_draft.model_copy(update={"missing": ["qty"]}))
    res = client.post("/api/commit", json={"draft_id": "d_8f2c", "confirm_text": "haan"})
    assert res.status_code == 409
    assert res.json()["error"]["code"] == "missing_fields"


def test_no_confirmation_gives_409_not_confirmed(client, hero_draft):
    repo.put_draft(hero_draft)
    res = client.post("/api/commit", json={"draft_id": "d_8f2c", "confirm_text": ""})
    assert res.status_code == 409
    assert res.json()["error"]["code"] == "not_confirmed"


def test_unknown_draft_gives_404(client):
    res = client.post("/api/commit", json={"draft_id": "d_nothing", "confirm_text": "haan"})
    assert res.status_code == 404
    assert res.json()["error"]["code"] == "not_found"


def test_committed_draft_cannot_be_committed_again(client, hero_draft):
    repo.put_draft(hero_draft)
    assert client.post("/api/commit", json={"draft_id": "d_8f2c", "confirm_text": "haan"}).status_code == 200
    res = client.post("/api/commit", json={"draft_id": "d_8f2c", "confirm_text": "haan"})
    assert res.status_code == 404
    assert repo.get_customer("c_ramesh").balance_paise == 450000


def test_browser_amount_is_not_trusted(client, hero_draft):
    lines = [hero_draft.lines[0], hero_draft.lines[1].model_copy(update={"amount_paise": 100})]
    repo.put_draft(hero_draft.model_copy(update={"lines": lines}))
    body = client.post("/api/commit", json={"draft_id": "d_8f2c", "confirm_text": "haan"}).json()
    assert body["entry"]["items"][0]["amount_paise"] == 370000


def test_version_change_gives_409_conflict(client, hero_draft):
    repo.put_draft(hero_draft)
    repo.table().update_item(
        Key={"PK": repo.pk(), "SK": "CUST#c_ramesh"},
        UpdateExpression="ADD version :one",
        ExpressionAttributeValues={":one": 1},
    )
    res = client.post("/api/commit", json={"draft_id": "d_8f2c", "confirm_text": "haan"})
    assert res.status_code == 409
    assert res.json()["error"]["code"] == "conflict"
    assert repo.get_draft("d_8f2c") is not None
