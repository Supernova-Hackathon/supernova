"""Product prices: add a product with a price, change the price, and old records with no price
(POST /api/products, PATCH /api/products/{id}, repo.update_product_price)."""

from datetime import datetime, timedelta, timezone

import pytest

from app.contracts.errors import ConflictError, MissingFieldsError, NotFoundError
from app.ledger import repo, totals
from app.ledger.commit import commit, line_rate, set_stock
from app.understand.draft_builder import build as build_draft
from app.understand import rules_parser

IST = timezone(timedelta(hours=5, minutes=30))
NOW = datetime(2026, 11, 29, 18, 4, 11, tzinfo=IST)


# --- reading ------------------------------------------------------------------------------------


def test_the_list_shows_each_price(seeded, client):
    res = client.get("/api/products")
    assert res.status_code == 200
    prices = {p["id"]: p["price_paise"] for p in res.json()}
    assert prices["p_oil"] == 185000 and prices["p_rice"] == 6000


def test_an_old_record_with_no_price_still_reads(seeded, client):
    """A record written before prices were kept: null, never ₹0, and the list still works."""
    repo.table().update_item(Key={"PK": repo.pk(), "SK": repo.prod_sk("p_rice")}, UpdateExpression="REMOVE pricePaise")
    assert repo.get_product("p_rice").price_paise is None
    res = client.get("/api/products")
    assert res.status_code == 200
    assert {p["id"]: p["price_paise"] for p in res.json()}["p_rice"] is None


def test_a_product_with_no_price_is_never_sold_at_zero(seeded, client):
    repo.table().update_item(Key={"PK": repo.pk(), "SK": repo.prod_sk("p_rice")}, UpdateExpression="REMOVE pricePaise")
    product = repo.get_product("p_rice")
    with pytest.raises(MissingFieldsError):
        line_rate(product, "kg")
    said = rules_parser.parse("Mohan ne 2 kilo chokha udhaar", repo.list_customers(), repo.list_products())
    draft = build_draft(said, "Mohan ne 2 kilo chokha udhaar")
    assert "price:p_rice" in draft.missing and not any(line.amount_paise for line in draft.lines if line.product_id)

    res = client.post("/api/turn", json={"text": "Mohan ne 2 kilo chokha udhaar"})
    assert res.status_code == 200 and res.json()["action"] == "ask"
    assert "bhav" in res.json()["say"].lower()

    # Restock needs no price, and setting the price makes it sellable again.
    assert set_stock("p_rice", 50, now=NOW).items[0].base_qty == -50000
    assert repo.update_product_price("p_rice", 6500).price_paise == 6500
    assert line_rate(repo.get_product("p_rice"), "kg") == 6500


# --- changing the price -------------------------------------------------------------------------


def test_patch_changes_the_price_only(seeded, client):
    before = repo.get_product("p_oil")
    res = client.patch("/api/products/p_oil", json={"price_paise": 190050})
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["price_paise"] == 190050 and body["version"] == before.version + 1
    after = repo.get_product("p_oil")
    assert (after.price_paise, after.stock_base, after.low_stock_at) == (190050, before.stock_base, before.low_stock_at)
    assert after.pack_units == before.pack_units
    assert totals.get_day_summary("2026-11-29").txn_count == 0  # no entry: a price is not a stock change


def test_the_new_price_is_used_for_the_next_sale(seeded):
    repo.update_product_price("p_oil", 180000)  # ₹1,800 a 15-litre peti → ₹120 a litre
    assert line_rate(repo.get_product("p_oil"), "peti") == 180000
    assert line_rate(repo.get_product("p_oil"), "litre") == 12000


def test_setting_the_stock_keeps_the_price(seeded, client):
    res = client.put("/api/products/p_oil/stock", json={"qty": 25})
    assert res.status_code == 200
    after = repo.get_product("p_oil")
    assert after.price_paise == 185000 and after.stock_base == 25 * 15000


def test_the_same_price_writes_nothing(seeded):
    before = repo.get_product("p_oil")
    assert repo.update_product_price("p_oil", 185000).version == before.version


def test_a_draft_read_back_at_the_old_price_cannot_be_saved(seeded, hero_draft):
    """The price change moves the version, so a card confirmed at the old price is refused."""
    repo.put_draft(hero_draft)
    repo.update_product_price("p_oil", 200000)
    with pytest.raises(ConflictError):
        commit(hero_draft, "haan", "voice", now=NOW)


@pytest.mark.parametrize("price", [-1, -100, 12.5, "450", None, True])
def test_a_bad_price_is_refused(seeded, client, price):
    res = client.patch("/api/products/p_oil", json={"price_paise": price})
    assert res.status_code == 422 and res.json()["error"]["code"] == "invalid_request"
    assert repo.get_product("p_oil").price_paise == 185000


def test_price_change_errors(seeded, client):
    assert client.patch("/api/products/p_nothing", json={"price_paise": 100}).status_code == 404
    assert client.patch("/api/products/p_oil", json={"price_paise": 100, "stock_base": 0}).status_code == 422
    with pytest.raises(NotFoundError):
        repo.update_product_price("p_nothing", 100)
    with pytest.raises(ValueError):
        repo.update_product_price("p_oil", -5)


# --- adding a product ---------------------------------------------------------------------------


def test_add_a_product_with_price_and_opening_stock(seeded, client):
    res = client.post("/api/products", json={"name": "  Ghee  Tin ", "unit": "Dabba", "price_paise": 55000, "qty": 12})
    assert res.status_code == 201, res.text
    p = res.json()
    assert (p["id"], p["name"], p["unit"], p["base_unit"]) == ("p_ghee_tin", "Ghee Tin", "dabba", "piece")
    assert (p["price_paise"], p["stock_base"], p["pack_units"]) == (55000, 12, {"dabba": 1})
    assert "ghee tin" in p["aliases"]
    # The opening stock is a "Stock set" entry of the day, so the day's stock change adds up.
    listed = {x["id"]: x for x in client.get("/api/products").json()}
    assert listed["p_ghee_tin"]["price_paise"] == 55000
    assert line_rate(repo.get_product("p_ghee_tin"), "dabba") == 55000


def test_add_a_product_sold_by_weight(seeded, client):
    p = client.post("/api/products", json={"name": "Jeeru", "unit": "kilo", "price_paise": 40000, "qty": 3}).json()
    assert (p["unit"], p["base_unit"], p["stock_base"]) == ("kg", "g", 3000)
    assert line_rate(repo.get_product(p["id"]), "gram") == 40  # ₹400 a kg → 40 paise a gram


def test_add_a_product_with_no_stock_and_a_gujarati_name(seeded, client):
    p = client.post("/api/products", json={"name": "ઘી", "unit": "packet", "price_paise": 0}).json()
    assert p["id"].startswith("p_") and p["stock_base"] == 0 and p["price_paise"] == 0 and p["low"] is True


def test_add_refuses_a_name_the_shop_has(seeded, client):
    for name in ("Oil", "tel", "TEL"):
        res = client.post("/api/products", json={"name": name, "unit": "peti", "price_paise": 100})
        assert res.status_code == 409 and res.json()["error"]["code"] == "product_exists"


@pytest.mark.parametrize(
    "body",
    [
        {"name": "Ghee", "unit": "dabba", "price_paise": -1},
        {"name": "Ghee", "unit": "dabba", "price_paise": 10.5},
        {"name": "Ghee", "unit": "dabba"},
        {"name": "", "unit": "dabba", "price_paise": 100},
        {"name": "Ghee", "unit": "2 kg", "price_paise": 100},
        {"name": "Ghee", "unit": "dabba", "price_paise": 100, "qty": -1},
    ],
)
def test_add_validates(seeded, client, body):
    assert client.post("/api/products", json=body).status_code == 422


def test_add_refuses_a_blank_name(seeded, client):
    assert client.post("/api/products", json={"name": "   ", "unit": "dabba", "price_paise": 100}).status_code == 400
