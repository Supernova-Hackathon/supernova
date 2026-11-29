"""Change one field of a working extraction (tasks B3.1 and B3.2).

Three ways in, one way to change a field:
- `answer`     — the reply to the question the dialog asked ("2 peti tel", "25", "Ramesh Patel")
- `correction` — "na, 850 hata" / "na, Mohan ne": the value type names the field
- `set_field`  — a tap on the card (`POST /api/drafts/{id}/edit`) with a field id and a typed value

Each returns a new ExtractionResult. The route builds the draft again from it and runs the dialog
again, so the draft builder still does the money math and the dialog still decides the next step.
"""

from __future__ import annotations

import re
from typing import Any, Iterable

from app.contracts.models import ExtractedCustomer, ExtractedItem, ExtractedPayment, ExtractionResult

from . import lexicon, numbers, rules_parser
from .match import match_customer
from .normalize import normalize

ITEM_FIELD = re.compile(r"^items\[(\d+)\]\.(qty|unit|product_id)$")
SLOT_CONF = 0.9


# ---------------------------------------------------------------------------
# set_field
# ---------------------------------------------------------------------------


def _without(seq: Iterable[str], *drop: str) -> list[str]:
    return [s for s in seq if s not in drop]


def set_field(e: ExtractionResult, field: str, value: Any) -> ExtractionResult:
    """One field, one typed value. Raises ValueError for an unknown field or a wrong value type."""
    missing, uncertain = list(e.missing), list(e.uncertain)

    if field == "customer":
        if not isinstance(value, ExtractedCustomer):
            raise ValueError("customer needs an ExtractedCustomer")
        unc = _without(uncertain, "customer") + ([] if value.match_id else ["customer"])
        return e.model_copy(update={"customer": value, "missing": _without(missing, "customer"), "uncertain": unc})

    if field in {"amount", "payment.amount_paise"}:
        paise = _int(value)
        drop = ("amount", "payment.amount_paise")
        if e.intent in {"payment", "mixed"}:
            payment = (e.payment or ExtractedPayment()).model_copy(update={"amount_paise": paise, "confidence": SLOT_CONF})
            return e.model_copy(update={"payment": payment, "missing": _without(missing, *drop),
                                        "uncertain": _without(uncertain, *drop)})
        return e.model_copy(update={"stated_total_paise": paise, "missing": _without(missing, *drop),
                                    "uncertain": _without(uncertain, *drop)})

    if field == "payment.mode":
        if value not in {"cash", "upi"}:
            raise ValueError("mode is cash or upi")
        payment = (e.payment or ExtractedPayment()).model_copy(update={"mode": value})
        return e.model_copy(update={"payment": payment})

    if field == "items":
        items = list(value)
        stale = [m for m in missing if m.startswith("items[")]
        missing = _without(missing, "items", *stale) + [f"items[{i}].qty" for i, it in enumerate(items) if it.qty is None]
        uncertain = [u for u in uncertain if not u.startswith("items[")]
        return e.model_copy(update={"items": items, "missing": missing, "uncertain": uncertain})

    m = ITEM_FIELD.match(field)
    if m:
        i, attr = int(m.group(1)), m.group(2)
        if i >= len(e.items):
            raise ValueError(f"no item {i}")
        if attr == "qty":
            value = _int(value)
            if value <= 0:
                raise ValueError("qty must be positive")
        items = list(e.items)
        items[i] = items[i].model_copy(update={attr: value, "confidence": SLOT_CONF})
        return e.model_copy(update={"items": items, "missing": _without(missing, field),
                                    "uncertain": _without(uncertain, field)})

    raise ValueError(f"unknown field {field}")


def _int(value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError("a whole number is needed")
    return value


def accept(e: ExtractionResult, field: str) -> ExtractionResult:
    """The shopkeeper said yes to an uncertain value ("Tame ₹450 kidhu?" → "haan"): keep it."""
    return e.model_copy(update={"uncertain": _without(e.uncertain, field)})


# ---------------------------------------------------------------------------
# Reading the words
# ---------------------------------------------------------------------------


def _numbers(text: str) -> list[numbers.NumberHit]:
    n = normalize(text)
    return [h for h in numbers.parse(n.tokens, n.language) if h.value is not None]


def _lex(text: str, kind: str) -> list[str]:
    n = normalize(text)
    found, i = [], 0
    while i < len(n.tokens):
        hit = lexicon.lookup_tokens(n.tokens, i) or lexicon.lookup_tokens(n.roman, i)
        if hit:
            if hit[0].kind == kind:
                found.append(hit[0].id)
            i += hit[1]
        else:
            i += 1
    return found


def read_customer(text: str, pool: list[Any]) -> ExtractedCustomer | None:
    """A spoken name → a customer from `pool` (all customers, or the candidates of a `choose`)."""
    said = rules_parser.parse(text, pool)
    if said.customer is not None:
        return said.customer
    # A bare name ("Ramesh Patel") with no other word: match it whole.
    result = match_customer(text, pool)
    if result.status == "match":
        return ExtractedCustomer(text=text.strip(), match_id=result.id, candidates=[result.id], confidence=0.95)
    if result.status in {"ambiguous", "low"}:
        return ExtractedCustomer(text=text.strip(), candidates=[c.id for c in result.candidates], confidence=0.6)
    return None


def new_customer_name(text: str) -> str:
    """ "kiran bhai" → "Kiran Bhai"; script names stay as said."""
    words = normalize(text).tokens
    return " ".join(w.capitalize() if w.isascii() else w for w in words) or text.strip()


# ---------------------------------------------------------------------------
# answer — B3.1
# ---------------------------------------------------------------------------


def answer(field: str, text: str, e: ExtractionResult, customers: list[Any], products: list[Any],
           candidates: list[Any] | None = None) -> ExtractionResult | None:
    """Read `text` as the answer to the question about `field`. None when it does not answer it.

    `pack_size:` answers are read by `pack_size_answer`: they change the product, not the extraction.
    """
    if field == "items":
        said = rules_parser.parse(text, customers, products)
        return set_field(e, "items", said.items) if said.items else None

    if field == "customer":
        found = read_customer(text, candidates or customers)
        if found is None and normalize(text).tokens:
            name = new_customer_name(text)
            found = ExtractedCustomer(text=name, match_id=None, candidates=[], confidence=0.6)
        return set_field(e, "customer", found) if found else None

    hits = _numbers(text)
    if field in {"amount", "payment.amount_paise"}:
        return set_field(e, field, hits[0].value * 100) if hits else None

    m = ITEM_FIELD.match(field)
    if m and m.group(2) == "qty" and hits:
        out = set_field(e, field, hits[0].value)
        units = _lex(text, "unit")
        return set_field(out, f"items[{m.group(1)}].unit", units[0]) if units else out
    return None


# Base units in one spoken unit of the answer: "25 kilo" → 25000 g.
_BASE_PER = {"g": {"kg": 1000, "gram": 1}, "ml": {"litre": 1000}, "piece": {"piece": 1, "packet": 1}}


def pack_size_answer(text: str, product: Any) -> int | None:
    """ "1 bori chokha ketla kilo?" → "25" → 25000 (g). None when the answer has no number."""
    hits = _numbers(text)
    if not hits:
        return None
    units = _lex(text, "unit")
    per = _BASE_PER.get(product.base_unit, {})
    default = product.pack_units.get(product.unit) or 1
    factor = per.get(units[0], default) if units else (per.get(product.unit) or default)
    return hits[0].value * factor


# ---------------------------------------------------------------------------
# correction — B3.2
# ---------------------------------------------------------------------------


def correction(text: str, e: ExtractionResult, customers: list[Any], products: list[Any]) -> tuple[ExtractionResult, list[str]] | None:
    """ "na, 850 hata" → the amount; "na, Mohan ne" → the customer; "na, 3 peti" → the qty.

    `text` is what follows the "na". The value type decides the field. Returns the changed extraction
    and the fields it changed, or None when nothing in the words names a field.
    """
    changed: list[str] = []
    hits = _numbers(text)
    units, prods, modes = _lex(text, "unit"), _lex(text, "product"), _lex(text, "mode")

    def item_index() -> int | None:
        for i, it in enumerate(e.items):
            if it.product_id in prods:
                return i
        return 0 if len(e.items) == 1 else None

    if hits:
        value = hits[0].value
        if units or prods:
            i = item_index()
            if i is None:
                return None
            e = set_field(e, f"items[{i}].qty", value)
            changed.append(f"items[{i}].qty")
            if units:
                e = set_field(e, f"items[{i}].unit", units[0])
                changed.append(f"items[{i}].unit")
        elif e.intent in {"payment", "mixed"}:
            e = set_field(e, "payment.amount_paise", value * 100)
            changed.append("payment.amount_paise")
        elif len(e.items) == 1:
            e = set_field(e, "items[0].qty", value)
            changed.append("items[0].qty")
        else:
            return None
    elif prods and len(e.items) == 1:
        e = set_field(e, "items[0].product_id", prods[0])
        changed.append("items[0].product_id")

    if modes and e.payment is not None:
        e = set_field(e, "payment.mode", modes[0])
        changed.append("payment.mode")

    said = rules_parser.parse(text, customers, products).customer
    current = e.customer.match_id if e.customer else None
    if said is not None and (said.match_id != current or not said.match_id):
        e = set_field(e, "customer", said)
        changed.append("customer")

    return (e, changed) if changed else None


def mark_low_confidence(e: ExtractionResult, text: str, low_tokens: Iterable[str]) -> ExtractionResult:
    """A number the speech-to-text heard with low confidence makes that value uncertain (B3.1 step 4)."""
    low = {t for tok in low_tokens for t in normalize(tok).tokens}
    if not low:
        return e
    n = normalize(text)
    uncertain = list(e.uncertain)
    for hit in numbers.parse(n.tokens, n.language):
        if not low & set(n.tokens[hit.start : hit.end]) or hit.value is None:
            continue
        if e.payment and e.payment.amount_paise == hit.value * 100 and "payment.amount_paise" not in uncertain:
            uncertain.append("payment.amount_paise")
        for i, item in enumerate(e.items):
            if item.qty == hit.value and f"items[{i}].qty" not in uncertain:
                uncertain.append(f"items[{i}].qty")
    return e.model_copy(update={"uncertain": uncertain})


# ---------------------------------------------------------------------------
# Never confirm a guessed number (B5.3) — checked on the transcript, after either parser
# ---------------------------------------------------------------------------

# A word between two numbers that offers a choice: "450 ke 850", "450 ya 850", "450 or 850".
_EITHER = frozenset({"ke", "ya", "yaa", "or", "athva", "athvaa", "કે", "અથવા", "या", "अथवा"})


def _paise(hit: numbers.NumberHit) -> int:
    return hit.value * 100 if hit.value is not None else hit.quarters * 25


def number_doubt(text: str, paise: int) -> tuple[bool, int | None]:
    """Is the amount `paise` a guess from `text`? Returns (doubt, the other reading in paise or None).

    A doubt: a two-reading word ("saadhi aath so"), an amount that is not whole rupees ("saadi... 50",
    "4.5", "dodh"), two numbers side by side ("chaar pachaas", "450 850") or a choice between two
    ("450 ke 850"). The parser's pick is never trusted then: the dialog asks.
    """
    n = normalize(text)
    hits = numbers.parse(n.tokens, n.language)
    for i, hit in enumerate(hits):
        if _paise(hit) != paise:
            continue
        if hit.ambiguous:
            return True, hit.alt * 100 if hit.alt is not None else None
        if hit.value is None:
            return True, None
        for other in (hits[i - 1] if i else None, hits[i + 1] if i + 1 < len(hits) else None):
            if other is None:
                continue
            lo, hi = (hit, other) if other.start > hit.start else (other, hit)
            gap, gap_roman = n.tokens[lo.end : hi.start], n.roman[lo.end : hi.start]
            if not gap or (len(gap) == 1 and (gap[0] in _EITHER or gap_roman[0] in _EITHER)):
                return True, _paise(other)
        return paise % 100 != 0, None
    # No clean number in the words gives this amount: a parser (or a model) worked it out. Ask.
    return True, None


def mark_unclear_numbers(e: ExtractionResult, text: str) -> ExtractionResult:
    """Make a guessed payment amount or item quantity uncertain, whichever parser read it."""
    uncertain = list(e.uncertain)
    if e.payment is not None and e.payment.amount_paise is not None and "payment.amount_paise" not in uncertain:
        if number_doubt(text, e.payment.amount_paise)[0]:
            uncertain.append("payment.amount_paise")
    for i, item in enumerate(e.items):
        field = f"items[{i}].qty"
        # A count is checked like rupees: qty 7 is "₹7" against the same words ("saat" or "saath"?).
        if item.qty is not None and field not in uncertain and number_doubt(text, item.qty * 100)[0]:
            uncertain.append(field)
    if uncertain == list(e.uncertain):
        return e
    return e.model_copy(update={"uncertain": uncertain})
