"""A4.3: the signed statement link, the statement text and the wa.me link."""

import logging
import time
from urllib.parse import unquote

import pytest
from fastapi import HTTPException

from app.api.routes import statements
from app.ledger import repo

PHONE = "9876543210"


def set_phone(customer_id: str, phone: str) -> None:
    repo.table().update_item(
        Key={"PK": repo.pk(), "SK": repo.cust_sk(customer_id)},
        UpdateExpression="SET phone = :p",
        ExpressionAttributeValues={":p": phone},
    )


def share(client, customer_id="c_ramesh"):
    res = client.post(f"/api/share/{customer_id}", headers={"Origin": "http://localhost:8080"})
    assert res.status_code == 200, res.text
    return res.json()


def test_the_link_opens_the_statement(client):
    body = share(client)
    assert body["link"].startswith("/s/")
    assert body["url"] == "http://localhost:8080" + body["link"]

    token = body["link"].removeprefix("/s/")
    res = client.get(f"/api/s/{token}")
    assert res.status_code == 200, res.text
    st = res.json()
    assert st["shop_name"] == "Demo Kirana Store" and st["customer_name"] == "Ramesh Bhai"
    assert st["balance_paise"] == 125000
    assert len(st["entries"]) == 5 and st["entries"][0]["ts"] > st["entries"][-1]["ts"]
    assert st["product_names"]["p_oil"] == "Oil"


def test_the_text_and_the_whatsapp_link(client):
    set_phone("c_ramesh", PHONE)
    body = share(client)
    assert body["text"] == f"Namaste Ramesh Bhai, Demo Kirana Store ma tamaru baaki ₹1,250 chhe. Hisaab juo: {body['url']}"
    assert body["whatsapp_url"].startswith(f"https://wa.me/91{PHONE}?text=")
    assert unquote(body["whatsapp_url"].split("?text=", 1)[1]) == body["text"]


def test_no_phone_gives_a_wa_me_link_with_no_number(client):
    assert share(client)["whatsapp_url"].startswith("https://wa.me/?text=")


def test_the_statement_never_shows_the_phone_number(client, caplog):
    set_phone("c_ramesh", PHONE)
    caplog.set_level(logging.DEBUG)
    token = share(client)["link"].removeprefix("/s/")
    res = client.get(f"/api/s/{token}")
    assert PHONE not in res.text and "phone" not in res.text
    assert PHONE not in caplog.text


@pytest.mark.parametrize("change", ["payload", "signature", "customer"])
def test_a_changed_token_gives_403(client, change):
    token = share(client)["link"].removeprefix("/s/")
    payload, signature = token.split(".")
    if change == "payload":
        token = ("A" if payload[0] != "A" else "B") + payload[1:] + "." + signature
    elif change == "signature":
        token = payload + "." + ("A" if signature[0] != "A" else "B") + signature[1:]
    else:  # a valid-looking token for another customer, without the secret
        token = statements.make_token("c_mohan", int(time.time()) + 3600, "guessed-secret")
    res = client.get(f"/api/s/{token}")
    assert res.status_code == 403 and res.json()["error"]["code"] == "forbidden"


@pytest.mark.parametrize("token", ["garbage", "a.b.c", "", "!!!.???"])
def test_a_broken_token_gives_403(client, token):
    assert client.get(f"/api/s/{token}x").status_code == 403


def test_an_expired_token_gives_403(client):
    secret = repo.get_profile()["shareSecret"]
    token = statements.make_token("c_ramesh", int(time.time()) - 1, secret)
    res = client.get(f"/api/s/{token}")
    assert res.status_code == 403 and res.json()["error"]["code"] == "forbidden"


def test_the_token_lasts_7_days():
    token = statements.make_token("c_ramesh", 1_000_000 + statements.TOKEN_TTL_S, "s")
    assert statements.read_token(token, "s", now=1_000_000 + 7 * 24 * 3600) == ("c_ramesh", 1_604_800)
    with pytest.raises(HTTPException):
        statements.read_token(token, "s", now=1_000_000 + 7 * 24 * 3600 + 1)


def test_an_unknown_customer_gives_404(client):
    assert client.post("/api/share/c_nobody").status_code == 404


@pytest.mark.parametrize(
    ("paise", "text"),
    [(0, "₹0"), (45000, "₹450"), (450000, "₹4,500"), (12500000, "₹1,25,000"), (123456789, "₹12,34,567.89"), (-5000, "-₹50")],
)
def test_rupees_use_indian_digit_groups(paise, text):
    assert statements.format_rupees(paise) == text


@pytest.mark.parametrize("phone", ["9876543210", "+91 98765 43210", "09876543210", "919876543210"])
def test_phone_numbers_become_one_wa_me_number(phone):
    assert statements.whatsapp_url(phone, "x") == "https://wa.me/919876543210?text=x"
