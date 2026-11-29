"""Rule parser: one sentence → `ExtractionResult` (task B2.1). The keyless path; it carries the demo alone.

    >>> parse("Ramesh bhai ne 450 rupiya cash aapya ane 2 peti tel udhaar lidhu").intent
    'mixed'

Steps (docs/tasks/B2.1.md):
1. Split the sentence at `ane / aur / and / ,` into clauses.
2. In each clause find the number, unit, product, direction and mode. The customer is looked for once,
   over the whole sentence, because a second clause rarely repeats the name.
3. Join the clauses. A payment clause and a credit clause give `mixed`.
4. Slots that cannot be filled go to `missing`; low-confidence slots go to `uncertain`.

"X ne ... aapya" is read as a payment *from* X (the Prompt's reading, PLAN.md section 6.4).
The parser never computes an amount from a rate: a sale's amount is the draft builder's job.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable

from app.contracts.models import (
    ExtractedCustomer,
    ExtractedItem,
    ExtractedPayment,
    ExtractionResult,
)

from . import lexicon, numbers
from .match import match_customer, match_product
from .normalize import HONORIFICS, Normalized, normalize

SEED = Path(__file__).resolve().parents[1] / "fixtures" / "seed.json"

# Clause joiners, compared on the romanized token.
JOINERS = frozenset({"ane", "and", "aur", "tatha"})

# Words the lexicon does not carry, compared on the romanized token. Parser-local on purpose:
# they only steer the intent and never become an id.
SALE_WORDS = frozenset({
    "vechya", "vechyu", "vechi", "vechyaa", "vecha", "becha", "bechi", "beche", "bechaa", "sold", "sell",
})
CREDIT_TAKE_WORDS = frozenset({"lidhu", "lidha", "lidhaa", "lidhun", "lidhi", "liya", "liyaa", "lie", "liye", "lena"})
ARRIVAL_WORDS = frozenset({
    "aavya", "aavyo", "aavyu", "aavyun", "aavi", "aaya", "aayaa", "aaye", "aayi", "aai", "received", "mila",
    "aavyaa",
})
QUERY_WORDS = frozenset({
    "ketlu", "ketalun", "ketli", "ketali", "ketla", "ketalaa", "ketlo", "kitna", "kitanaa", "kitni", "kitani",
    "kitne", "kitane", "how", "bataavo", "bataao", "batao", "batavo", "hisaab", "hisab",
})
STOCK_WORDS = frozenset({"bachyu", "bachyun", "bachi", "bacha", "bachaa", "bache", "left", "stock", "remaining"})
BALANCE_WORDS = frozenset({"baaki", "baki", "balance", "due", "bakaaya"})
DAY_WORDS = frozenset({"aaj", "aaje", "today", "total", "hisaab", "hisab", "din"})
# Never a customer name, even when the fuzzy score says so ("e" scores 90 against "Ramesh").
NOT_A_NAME = frozenset({
    "ne", "e", "nu", "nun", "no", "ni", "na", "ka", "kaa", "ki", "kii", "ko", "se", "ma", "maan", "mein", "par",
    "of", "in", "on", "the", "to", "from", "give", "rupiya", "rupaye", "rupees", "rs", "inr", "karya", "karyaa",
    "karavya", "karaavyaa", "kie", "kiya", "diya", "diyaa", "hai", "hain", "chhe", "che",
}) | JOINERS | SALE_WORDS | CREDIT_TAKE_WORDS | ARRIVAL_WORDS | QUERY_WORDS | STOCK_WORDS | BALANCE_WORDS | DAY_WORDS

CUSTOMER_MATCH_CONF = 0.95
CUSTOMER_LOW_CONF = 0.6
SLOT_CONF = 0.9
SLOT_LOW_CONF = 0.6

_LATIN = re.compile(r"^[a-z]")


@lru_cache
def _seed() -> dict:
    return json.loads(SEED.read_text(encoding="utf-8"))


def _get(obj: Any, name: str, default: Any = None) -> Any:
    return obj.get(name, default) if isinstance(obj, dict) else getattr(obj, name, default)


# ---------------------------------------------------------------------------
# Token marks
# ---------------------------------------------------------------------------


@dataclass
class Mark:
    """What one token position means. A lexicon phrase marks every token it covers."""

    kind: str | None = None  # product | unit | direction | mode | joiner
    id: str | None = None
    low: bool = False  # a fuzzy product match, not a lexicon hit


@dataclass
class Clause:
    start: int
    end: int
    numbers: list[numbers.NumberHit] = field(default_factory=list)
    products: list[tuple[int, str]] = field(default_factory=list)  # (token index, product id)
    fuzzy: set[int] = field(default_factory=set)  # token indexes of fuzzy product matches
    units: list[tuple[int, str]] = field(default_factory=list)
    directions: set[str] = field(default_factory=set)
    modes: list[str] = field(default_factory=list)
    words: set[str] = field(default_factory=set)  # romanized tokens


def _mark(n: Normalized) -> list[Mark]:
    marks = [Mark() for _ in n.tokens]
    i = 0
    while i < len(n.tokens):
        hit = lexicon.lookup_tokens(n.tokens, i) or lexicon.lookup_tokens(n.roman, i)
        if hit:
            entry, size = hit
            for j in range(i, i + size):
                marks[j] = Mark(entry.kind, entry.id)
            i += size
            continue
        if n.roman[i] in JOINERS:
            marks[i] = Mark("joiner")
        i += 1
    return marks


def _mark_fuzzy_products(n: Normalized, marks: list[Mark], skip: int | None) -> None:
    """Product words the lexicon does not know ("shakkarr"): a fuzzy match, flagged uncertain later."""
    for i, (tok, rom) in enumerate(zip(n.tokens, n.roman)):
        if i == skip or marks[i].kind or rom in NOT_A_NAME or rom in HONORIFICS or len(rom) < 4:
            continue
        if rom.isdigit() or numbers.parse([tok], n.language):
            continue
        m = match_product(tok)
        if m.status in {"match", "low"}:
            marks[i] = Mark("product", m.candidates[0].id, low=True)


def _clauses(n: Normalized, marks: list[Mark]) -> list[Clause]:
    bounds: list[tuple[int, int]] = []
    start = 0
    breaks = set(n.breaks)  # a comma or a danda splits clauses too: "…aapya, 2 peti tel udhaar" (B3.5)
    for i, m in enumerate(marks):
        if m.kind == "joiner":
            bounds.append((start, i))
            start = i + 1
        elif i in breaks and i > start:
            bounds.append((start, i))
            start = i
    bounds.append((start, len(marks)))

    hits = [h for h in numbers.parse(n.tokens, n.language) if not any(marks[j].kind for j in range(h.start, h.end))]
    clauses = []
    for s, e in bounds:
        if s >= e:
            continue
        c = Clause(s, e, words=set(n.roman[s:e]))
        c.numbers = [h for h in hits if s <= h.start < e]
        for i in range(s, e):
            m = marks[i]
            if m.kind == "product" and (not c.products or c.products[-1][0] != i - 1 or c.products[-1][1] != m.id):
                c.products.append((i, m.id))
                if m.low:
                    c.fuzzy.add(i)
            elif m.kind == "unit" and (not c.units or c.units[-1][0] != i - 1):
                c.units.append((i, m.id))
            elif m.kind == "direction":
                c.directions.add(m.id)
            elif m.kind == "mode" and m.id not in c.modes:
                c.modes.append(m.id)
        clauses.append(c)
    return clauses


# ---------------------------------------------------------------------------
# Customer
# ---------------------------------------------------------------------------


def _customer(n: Normalized, marks: list[Mark], customers: list[Any]) -> tuple[ExtractedCustomer | None, int | None]:
    hon = dict(n.honorifics)
    best = None  # (score, index, result)
    for i, (tok, rom) in enumerate(zip(n.tokens, n.roman)):
        if marks[i].kind or rom in NOT_A_NAME or rom in HONORIFICS or tok in HONORIFICS or len(rom) < 3:
            continue
        if rom.isdigit() or numbers.parse([tok], n.language):
            continue
        result = match_customer(tok, customers)
        if result.status == "unknown":
            continue
        rank = ({"match": 2, "ambiguous": 1, "low": 0}[result.status], result.candidates[0].score)
        if best is None or rank > best[0]:
            best = (rank, i, result)
    if best is None:
        return _unknown_customer(n, marks)
    _, i, result = best
    name = n.tokens[i].capitalize() if _LATIN.match(n.tokens[i]) else n.tokens[i]
    text = f"{name} {hon[i]}" if i in hon else name
    if result.status == "match":
        found = ExtractedCustomer(
            text=text, match_id=result.id, candidates=[c.id for c in result.candidates], confidence=CUSTOMER_MATCH_CONF
        )
    else:
        found = ExtractedCustomer(
            text=text, match_id=None, candidates=[c.id for c in result.candidates], confidence=CUSTOMER_LOW_CONF
        )
    return found, i


def _unknown_customer(n: Normalized, marks: list[Mark]) -> tuple[ExtractedCustomer | None, int | None]:
    """A name the shop does not know, kept when an honorific follows it ("Kiran bhai"): the dialog then
    asks "Navo customer 'Kiran bhai' banavu?" (check 6). Without an honorific, nothing is guessed."""
    for i, hon in n.honorifics:
        tok, rom = n.tokens[i], n.roman[i]
        if marks[i].kind or rom in NOT_A_NAME or len(rom) < 3 or rom.isdigit() or numbers.parse([tok], n.language):
            continue
        name = tok.capitalize() if _LATIN.match(tok) else tok
        return ExtractedCustomer(text=f"{name} {hon}", match_id=None, candidates=[], confidence=CUSTOMER_LOW_CONF), i
    return None, None


# ---------------------------------------------------------------------------
# Clauses → lines
# ---------------------------------------------------------------------------


@dataclass
class Line:
    kind: str  # payment | credit_sale | cash_sale | restock
    amount_paise: int | None = None
    mode: str | None = None
    items: list[ExtractedItem] = field(default_factory=list)
    uncertain: list[str] = field(default_factory=list)
    stated_total_paise: int | None = None


def _items(n: Normalized, c: Clause, sale_units: dict[str, str]) -> tuple[list[ExtractedItem], list[numbers.NumberHit], list[str]]:
    """Items of one clause, the number hits they used, and their uncertain slots."""
    items: list[ExtractedItem] = []
    used: list[numbers.NumberHit] = []
    uncertain: list[str] = []
    for pos, pid in c.products:
        # The unit is the nearest unit word before the product (skipping "of"), else one up to 3 words
        # after it with no other product between: "atta 10 kg", "dudh na 10 packet" (B5.1).
        unit = next(((i, u) for i, u in reversed(c.units) if i < pos and pos - i <= 3), None)
        others = {p for p, _ in c.products if p != pos}
        unit = unit or next(
            ((i, u) for i, u in c.units if i > pos and i - pos <= 3 and not any(pos < p < i for p in others)), None
        )
        anchor = unit[0] if unit and unit[0] < pos else pos
        qty_hit = next((h for h in reversed(c.numbers) if h.end <= anchor and anchor - h.end <= 1 and h not in used), None)
        if qty_hit is None and unit and unit[0] > pos:
            qty_hit = next((h for h in c.numbers if h.end == unit[0] and h not in used), None)
        if qty_hit:
            used.append(qty_hit)
        start = min(p for p in (qty_hit.start if qty_hit else pos, unit[0] if unit else pos, pos))
        end = max(pos, unit[0] if unit else pos) + 1
        qty = qty_hit.value if qty_hit else None
        unit_id = unit[1] if unit else (sale_units.get(pid) if qty is not None else None)
        idx = len(items)
        conf = SLOT_CONF
        if qty_hit and (qty_hit.ambiguous or qty_hit.value is None):
            uncertain.append(f"items[{idx}].qty")
            conf = SLOT_LOW_CONF
        if pos in c.fuzzy:
            uncertain.append(f"items[{idx}].product_id")
            conf = SLOT_LOW_CONF
        items.append(
            ExtractedItem(text=" ".join(n.tokens[start:end]), product_id=pid, qty=qty, unit=unit_id, confidence=conf)
        )
    return items, used, uncertain


def _line(n: Normalized, c: Clause, has_customer: bool, sale_units: dict[str, str]) -> Line | None:
    items, used, uncertain = _items(n, c, sale_units)
    free = [h for h in c.numbers if h not in used]
    mode = c.modes[0] if c.modes else None
    credit = "credit" in c.directions or bool(c.words & CREDIT_TAKE_WORDS)
    sale = bool(c.words & SALE_WORDS)
    arrival = bool(c.words & ARRIVAL_WORDS) or "payment_in" in c.directions

    # Goods found only by a fuzzy spelling match, with no number, unit, money or deal word around
    # them, are not an entry: "Hello hello mic testing" must not become a restock (B5.3).
    only_fuzzy = items and all(pos in c.fuzzy for pos, _ in c.products)
    if only_fuzzy and not (c.numbers or c.units or c.directions or c.modes or credit or sale or arrival):
        items = []
        uncertain = [u for u in uncertain if not u.startswith("items[")]

    if items:
        if credit:
            kind = "credit_sale"
        elif sale or (mode and not has_customer):
            kind = "cash_sale"
        elif not has_customer:
            kind = "restock"
        else:
            kind = "credit_sale"  # a customer with goods and no money word: goods taken on the khata
        return Line(kind, mode=mode if kind == "cash_sale" else None, items=items, uncertain=uncertain)

    amount = None
    if free:
        hit = free[0]
        if hit.value is not None:
            amount = hit.value * 100
        else:
            amount = hit.quarters * 25  # ₹1.50 → 150 paise; quarters keep it integer
        if hit.ambiguous:
            uncertain.append("payment.amount_paise")
    if credit:
        # "Ramesh ne udhaar aapyu" / "Ramesh ne 500 udhaar": goods on credit, ask for the items.
        # A spoken amount is kept as the stated total; the draft builder checks it against the items.
        return Line("credit_sale", stated_total_paise=amount, uncertain=uncertain)
    if free or mode or arrival or "payment_in" in c.directions:
        if not free and not mode and not has_customer:
            return None  # a lone "aavya" says nothing
        return Line("payment", amount_paise=amount, mode=mode, uncertain=uncertain)
    return None


# ---------------------------------------------------------------------------
# Queries
# ---------------------------------------------------------------------------


def _query(n: Normalized, marks: list[Mark], customer: ExtractedCustomer | None) -> ExtractionResult | None:
    words = set(n.roman)
    asking = bool(words & QUERY_WORDS) or n.raw.strip().endswith("?")
    if not asking:
        return None
    products = list(dict.fromkeys(m.id for m in marks if m.kind == "product"))
    if words & STOCK_WORDS or (products and not customer):
        items = [ExtractedItem(text=pid, product_id=pid) for pid in products]
        missing = [] if items else ["items"]
        return ExtractionResult(intent="query_stock", items=items, missing=missing, language=n.language, parser="rules")
    if customer and (words & BALANCE_WORDS or not products):
        uncertain = [] if customer.match_id else ["customer"]
        return ExtractionResult(
            intent="query_balance", customer=customer, uncertain=uncertain, language=n.language, parser="rules"
        )
    if not customer and (words & DAY_WORDS or words & QUERY_WORDS):
        return ExtractionResult(intent="query_day", language=n.language, parser="rules")
    return None


# ---------------------------------------------------------------------------
# Public
# ---------------------------------------------------------------------------


def _intent(lines: list[Line]) -> str:
    kinds = {line.kind for line in lines}
    if len(kinds) == 1:
        return kinds.pop()
    if "payment" in kinds:
        return "mixed"
    return lines[0].kind


def _payment(lines: list[Line]) -> ExtractedPayment | None:
    pay = next((line for line in lines if line.kind == "payment"), None)
    if pay:
        conf = SLOT_LOW_CONF if pay.uncertain else SLOT_CONF
        return ExtractedPayment(amount_paise=pay.amount_paise, mode=pay.mode, confidence=conf)
    mode = next((line.mode for line in lines if line.kind == "cash_sale" and line.mode), None)
    return ExtractedPayment(amount_paise=None, mode=mode, confidence=SLOT_CONF) if mode else None


def _join_items(lines: list[Line]) -> tuple[list[ExtractedItem], list[str]]:
    """All items in sentence order, with each line's `items[i]` paths shifted to the joined list."""
    items: list[ExtractedItem] = []
    uncertain: list[str] = []
    for line in lines:
        offset = len(items)
        for u in line.uncertain:
            uncertain.append(re.sub(r"items\[(\d+)\]", lambda m: f"items[{int(m.group(1)) + offset}]", u))
        items.extend(line.items)
    return items, uncertain


def _missing(intent: str, lines: list[Line], customer, payment, items: list[ExtractedItem]) -> list[str]:
    missing: list[str] = []
    if intent in {"payment", "credit_sale", "mixed"} and customer is None:
        missing.append("customer")
    if intent in {"payment", "mixed"} and (payment is None or payment.amount_paise is None):
        missing.append("amount")
    goods_lines = any(line.kind != "payment" for line in lines)
    if goods_lines and not items:
        missing.append("items")
    missing.extend(f"items[{i}].qty" for i, item in enumerate(items) if item.qty is None)
    return missing


def parse(text: str, customers: Iterable[Any] | None = None, products: Iterable[Any] | None = None) -> ExtractionResult:
    """Parse one sentence. `customers` / `products`: dicts or models; the seed is used when None."""
    customers = list(customers) if customers is not None else _seed()["customers"]
    products = list(products) if products is not None else _seed()["products"]
    sale_units = {_get(p, "id"): _get(p, "unit") for p in products}

    n = normalize(text or "")
    if not n.tokens:
        return ExtractionResult(intent=None, missing=["intent"], language=n.language, parser="rules")

    marks = _mark(n)
    customer, name_at = _customer(n, marks, customers)
    _mark_fuzzy_products(n, marks, name_at)
    query = _query(n, marks, customer)
    if query:
        return query

    lines = [line for c in _clauses(n, marks) if (line := _line(n, c, customer is not None, sale_units))]
    if not lines:
        return ExtractionResult(intent=None, customer=customer, missing=["intent"], language=n.language, parser="rules")
    intent = _intent(lines)
    payment = _payment(lines)
    items, uncertain = _join_items(lines)
    missing = _missing(intent, lines, customer, payment, items)
    if customer and customer.match_id is None:
        uncertain.append("customer")

    return ExtractionResult(
        intent=intent,
        customer=customer,
        payment=payment,
        items=items,
        stated_total_paise=next((line.stated_total_paise for line in lines if line.stated_total_paise), None),
        missing=list(dict.fromkeys(missing)),
        uncertain=list(dict.fromkeys(uncertain)),
        language=n.language,
        parser="rules",
    )


__all__ = ["parse"]
