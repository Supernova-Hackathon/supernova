"""Change a customer's name and phone (repo.update_customer, PATCH /api/customers/{id})."""

import pytest

from app.contracts.errors import ConflictError, NotFoundError
from app.ledger import repo
from app.understand import rules_parser
from app.understand.match import match_customer


def test_rename_keeps_the_old_name_as_an_alias(seeded):
    repo.create_customer("c_kanu", "Kanu Bhai")
    updated = repo.update_customer("c_kanu", name="  Kanaiyalal   Desai ")
    assert updated.name == "Kanaiyalal Desai" and updated.version == 1
    assert updated.aliases == ["kanu bhai", "kanaiyalal desai"]
    assert updated.balance_paise == 0

    customers = repo.list_customers()
    assert match_customer("Kanu Bhai", customers).id == "c_kanu"
    assert match_customer("Kanaiyalal Desai", customers).id == "c_kanu"
    said = rules_parser.parse("Kanu bhai ne 100 rupiya aapya", customers, repo.list_products())
    assert said.customer is not None and said.customer.match_id == "c_kanu"


def test_aliases_are_not_duplicated(seeded):
    updated = repo.update_customer("c_ramesh", name="RAMESH")  # "ramesh" is already an alias
    aliases_lower = [a.casefold() for a in updated.aliases]
    assert len(aliases_lower) == len(set(aliases_lower))
    assert "ramesh bhai" in aliases_lower and updated.name == "RAMESH"
    assert updated.balance_paise == 125000


def test_phone_set_kept_and_cleared(seeded):
    assert repo.update_customer("c_mohan", phone="98765 43210").phone == "98765 43210"
    assert repo.update_customer("c_mohan", name="Mohan Bhai").phone == "98765 43210"  # left out: kept
    assert repo.update_customer("c_mohan", phone="").phone is None


def test_errors(seeded, monkeypatch):
    with pytest.raises(NotFoundError):
        repo.update_customer("c_nobody", name="X")
    with pytest.raises(ValueError):
        repo.update_customer("c_mohan", name="   ")

    real_table = repo.table

    class Stale:
        """get_item returns a stale copy (an old version); every other call goes to the table."""

        def __init__(self):
            self.t = real_table()
            self.item = dict(self.t.get_item(Key={"PK": repo.pk(), "SK": repo.cust_sk("c_mohan")})["Item"])

        def get_item(self, **_kw):
            return {"Item": self.item}

        def __getattr__(self, name):
            return getattr(self.t, name)

    stale = Stale()
    repo.update_customer("c_mohan", phone="1")  # the version moves on after the stale read
    monkeypatch.setattr(repo, "table", lambda: stale)
    with pytest.raises(ConflictError):
        repo.update_customer("c_mohan", name="Mohanlal")
    monkeypatch.undo()
    assert repo.get_customer("c_mohan").name == "Mohan Bhai"


def test_route(client):
    r = client.patch("/api/customers/c_suresh", json={"name": "Suresh Kumar Patel", "phone": "9876543210"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["name"] == "Suresh Kumar Patel" and body["phone"] == "9876543210"
    assert "suresh patel" in body["aliases"] and "suresh kumar patel" in body["aliases"]

    r = client.patch("/api/customers/c_suresh", json={"phone": None})
    assert r.status_code == 200 and r.json()["phone"] is None and r.json()["name"] == "Suresh Kumar Patel"

    assert client.get("/api/customers/c_suresh").json()["name"] == "Suresh Kumar Patel"
    assert client.patch("/api/customers/c_nobody", json={"name": "X"}).status_code == 404
    assert client.patch("/api/customers/c_suresh", json={"phone": "call me"}).status_code == 422
    assert client.patch("/api/customers/c_suresh", json={"name": "   "}).status_code == 400
    assert client.patch("/api/customers/c_suresh", json={"name": ""}).status_code == 422

    # The old name still finds the customer by voice or typing.
    r = client.post("/api/turn", json={"text": "Suresh Patel nu baaki ketlu?"})
    assert r.status_code == 200
    assert r.json()["answer"]["customer_id"] == "c_suresh"
