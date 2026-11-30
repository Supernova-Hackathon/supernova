"""The statement share routes (A4.3). PLAN.md section 9, rule 6.

The share link is read-only, signed with the `shareSecret` of the shop, expires in 7 days and shows
one customer's statement. It never shows the phone number. The phone number goes only into the
`wa.me` link. There is no WhatsApp API: the user taps Send in WhatsApp.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import re
import time
from datetime import datetime
from urllib.parse import quote
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, StrictInt

from app.config import get_settings
from app.contracts.errors import NotFoundError
from app.contracts.models import EntryItem, EntryType, Mode
from app.ledger import repo

router = APIRouter(tags=["statements"])

TOKEN_TTL_S = 7 * 24 * 60 * 60
STATEMENT_ENTRIES = 20

TEMPLATES = {
    "gu-Latn": "Namaste {name}, {shop} ma tamaru baaki {amount} chhe. Hisaab juo: {url}",
    "gu-Gujr": "નમસ્તે {name}, {shop} માં તમારું બાકી {amount} છે. હિસાબ જુઓ: {url}",
    "hi": "नमस्ते {name}, {shop} में आपका बाकी {amount} है। हिसाब देखें: {url}",
    "en": "Hello {name}, your balance at {shop} is {amount}. Statement: {url}",
}


class ShareResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    link: str  # "/s/<token>", the path of the statement page
    url: str  # the full link that goes into the message
    text: str
    whatsapp_url: str
    expires_at: datetime


class StatementEntry(BaseModel):
    """One entry on the statement. No raw text, no phone number, no internal fields."""

    model_config = ConfigDict(extra="forbid")

    id: str
    ts: datetime
    type: EntryType
    items: list[EntryItem]
    cash_paise: StrictInt
    credit_paise: StrictInt
    mode: Mode | None = None
    reverses_id: str | None = None
    replaces_id: str | None = None  # a corrected copy: the entry it replaces
    replaced_by: str | None = None  # undone or edited: the reversal that cancels it


class StatementResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    shop_name: str
    customer_name: str
    balance_paise: StrictInt
    entries: list[StatementEntry]
    product_names: dict[str, str]
    expires_at: datetime


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@router.post("/share/{customer_id}", response_model=ShareResponse)
def share(customer_id: str, request: Request) -> ShareResponse:
    customer = repo.get_customer(customer_id)
    if customer is None:
        raise NotFoundError(f"Customer {customer_id} not found")
    profile = _profile()
    exp = int(time.time()) + TOKEN_TTL_S
    token = make_token(customer.id, exp, profile["shareSecret"])

    link = f"/s/{token}"
    url = _origin(request) + link
    template = TEMPLATES.get(profile.get("language") or "gu-Latn", TEMPLATES["gu-Latn"])
    text = template.format(
        name=customer.name, shop=profile.get("name", ""), amount=format_rupees(customer.balance_paise), url=url
    )
    return ShareResponse(
        link=link, url=url, text=text, whatsapp_url=whatsapp_url(customer.phone, text), expires_at=_at(exp)
    )


@router.get("/s/{token}", response_model=StatementResponse)
def statement(token: str) -> StatementResponse:
    profile = _profile()
    customer_id, exp = read_token(token, profile["shareSecret"])
    customer = repo.get_customer(customer_id)
    if customer is None:
        raise NotFoundError("Customer not found")
    entries = repo.list_customer_entries(customer.id, limit=STATEMENT_ENTRIES)
    product_ids = sorted({i.product_id for e in entries for i in e.items})
    names = {pid: p.name for pid in product_ids if (p := repo.get_product(pid)) is not None}
    return StatementResponse(
        shop_name=profile.get("name", ""),
        customer_name=customer.name,
        balance_paise=customer.balance_paise,
        entries=[
            StatementEntry(
                id=e.id, ts=e.ts, type=e.type, items=e.items, cash_paise=e.cash_paise,
                credit_paise=e.credit_paise, mode=e.mode, reverses_id=e.reverses_id,
                replaces_id=e.replaces_id, replaced_by=e.replaced_by,
            )
            for e in entries
        ],
        product_names=names,
        expires_at=_at(exp),
    )


# ---------------------------------------------------------------------------
# The token: base64url("<customer_id>.<exp>") + "." + base64url(HMAC-SHA256)
# ---------------------------------------------------------------------------


def make_token(customer_id: str, exp: int, secret: str) -> str:
    payload = _b64(f"{customer_id}.{exp}".encode())
    return f"{payload}.{_sign(payload, secret)}"


def read_token(token: str, secret: str, now: int | None = None) -> tuple[str, int]:
    """Return (customer_id, exp). A changed, broken or expired token gives HTTP 403."""
    try:
        payload, signature = token.split(".")
        if not hmac.compare_digest(signature, _sign(payload, secret)):
            raise ValueError("bad signature")
        customer_id, exp_text = _unb64(payload).decode().rsplit(".", 1)
        exp = int(exp_text)
    except (ValueError, UnicodeDecodeError) as exc:
        raise HTTPException(status_code=403, detail="Statement link is not valid") from exc
    if exp < (now if now is not None else int(time.time())):
        raise HTTPException(status_code=403, detail="Statement link has expired")
    return customer_id, exp


def _sign(payload: str, secret: str) -> str:
    return _b64(hmac.new(secret.encode(), payload.encode(), hashlib.sha256).digest())


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _unb64(text: str) -> bytes:
    if not re.fullmatch(r"[A-Za-z0-9_-]+", text):
        raise ValueError("not base64url")
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


# ---------------------------------------------------------------------------
# Text helpers
# ---------------------------------------------------------------------------


def format_rupees(paise: int) -> str:
    """₹ with Indian digit groups: 450000 paise is "₹4,500", 12500000 is "₹1,25,000"."""
    sign = "-" if paise < 0 else ""
    rupees, rest = divmod(abs(paise), 100)
    digits = str(rupees)
    if len(digits) > 3:
        head, tail = digits[:-3], digits[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        digits = ",".join([head, *groups, tail]) if head else ",".join([*groups, tail])
    return f"{sign}₹{digits}" + (f".{rest:02d}" if rest else "")


def whatsapp_url(phone: str | None, text: str) -> str:
    """The `wa.me` link. A 10-digit Indian number gets the 91 country code. No number: the user picks the chat."""
    number = re.sub(r"\D", "", phone or "")
    if len(number) == 11 and number.startswith("0"):
        number = number[1:]
    if len(number) == 10:
        number = "91" + number
    return f"https://wa.me/{number}?text={quote(text, safe='')}"


def _origin(request: Request) -> str:
    """The scheme and host the browser used. The browser sends Origin with a POST."""
    origin = request.headers.get("origin")
    if origin and re.fullmatch(r"https?://[A-Za-z0-9.\-]+(:\d+)?", origin):
        return origin
    return str(request.base_url).rstrip("/")


def _profile() -> dict:
    profile = repo.get_profile()
    if not profile or not profile.get("shareSecret"):
        raise NotFoundError("Shop profile not found")
    return profile


def _at(epoch: int) -> datetime:
    return datetime.fromtimestamp(epoch, ZoneInfo(get_settings().shop_timezone))
