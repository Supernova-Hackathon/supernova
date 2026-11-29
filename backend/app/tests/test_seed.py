import json

from app.ledger import repo, seed


def test_first_start_seeds_and_second_start_adds_nothing(db):
    seed.ensure_ready()
    assert len(repo.list_customers()) == 4
    assert len(repo.list_products()) == 6
    secret = repo.get_profile()["shareSecret"]

    seed.ensure_ready()
    assert len(repo.list_customers()) == 4
    assert repo.get_profile()["shareSecret"] == secret


def test_seed_balances_match_seed_entries():
    data = json.loads(seed.SEED_FILE.read_text(encoding="utf-8"))
    for c in data["customers"]:
        entries = [e for e in data["entries"] if e["customerId"] == c["id"]]
        assert len(entries) == 5
        assert sum(e["creditPaise"] - e["cashPaise"] for e in entries) == c["balancePaise"], c["id"]
        for e in entries:
            assert sum(i["amountPaise"] for i in e["items"]) == e["creditPaise"]
            for i in e["items"]:
                assert i["qty"] * i["ratePaise"] == i["amountPaise"]


def test_hero_values(db):
    seed.ensure_ready()
    assert repo.get_customer("c_ramesh").balance_paise == 125000
    oil = repo.get_product("p_oil")
    assert oil.price_paise == 185000
    assert oil.stock_base // oil.pack_units["peti"] == 20


def test_draft_round_trip(db):
    from app.contracts.models import Draft
    from app.tests.test_contracts import load

    seed.ensure_ready()
    draft = Draft.model_validate(load("hero_draft.json"))
    repo.put_draft(draft)
    assert repo.get_draft("d_8f2c") == draft
    assert repo.get_draft("d_missing") is None
