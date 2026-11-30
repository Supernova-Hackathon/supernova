"""POST /api/turn and POST /api/drafts/{id}/edit (tasks B2.5, B2.6, B3.1, B3.2). Person B owns this file.

    normalize → (1) noise → (2) global intent
              → with a draft open: "na, …" correction (B3.2) or the answer to the question (B3.1)
              → (3) parser → draft builder → (4–9) dialog → reply

A turn never writes a ledger entry, except a confirmation of an open, complete draft: that calls
`ledger.commit.commit` (work-orders section 5.6) and speaks the stored result. An answer or a
correction changes one field of the working extraction; the draft is then built again, so the money
math stays in the draft builder and the next step stays in the dialog.
"""

from __future__ import annotations

import re
from datetime import date as Date
from zoneinfo import ZoneInfo
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict

from app.config import get_settings
from app.contracts.errors import (
    ConflictError,
    DuplicateError,
    KhataError,
    MissingFieldsError,
    NotConfirmedError,
    NotFoundError,
    UndoNotAllowedError,
)
from app.contracts.models import (
    Candidate,
    Draft,
    EntryRef,
    ErrorDetail,
    ExtractedCustomer,
    ExtractionResult,
    TurnRequest,
    TurnResponse,
)
from app.ledger import commit as ledger
from app.ledger import repo, totals
from app.providers import router as providers
from app.providers.llm import rules
from app.understand import (
    clarify,
    dialog,
    draft_builder,
    edit_entry,
    lexicon,
    openai_parser,
    replies,
    rules_parser,
)
from app.understand.normalize import Normalized, normalize, romanize

router = APIRouter(tags=["turn"])

QUERY_INTENTS = {"query_balance", "query_day", "query_stock"}
SHORT_ANSWER = 2  # tokens; a short answer keeps the language of the open draft (PLAN.md section 6.5)
ASKING = {"ask", "choose", "new_customer", "open_field_for_typing"}


@router.post("/turn", response_model=TurnResponse)
def turn(body: TurnRequest) -> TurnResponse:
    n = normalize(body.text)
    draft = repo.get_draft(body.draft_id) if body.draft_id else None
    lang = _language(n, draft, body.language_hint)

    # 1. Empty or noise: never parse it, make no draft.
    # A card that sends a draft id (open or expired) is answering, and a global word ("undo",
    # "cancel") is a whole command: one word is enough for either.
    one_word_ok = bool(body.draft_id) or lexicon.global_intent(n.tokens) is not None
    confidence = dialog.gate_confidence(body.stt_provider, body.stt_confidence)  # browser speech only
    if dialog.is_noise(n, confidence, has_draft=one_word_ok):
        return TurnResponse(action="repeat", language=lang, say=replies.say("repeat", lang), draft=draft)

    # 2. Global intent: handle and stop.
    intent = lexicon.global_intent(n.tokens)
    if intent:
        return _global(intent, body, draft, lang)

    # "Ramesh ne udhaar aapu ke nahi?": facts only, never advice (B4.4). Before either parser runs.
    if dialog.is_credit_advice(n):
        return _advice(body.text, lang)

    if draft is not None:
        # "na, 850 hata" / "na, Mohan ne": a correction of the open draft (B3.2).
        if len(n.tokens) > 1 and lexicon.global_intent(n.tokens[:1]) == "reject":
            return _correct(draft, " ".join(n.tokens[1:]), lang)
        # The answer to the question the card asked (B3.1).
        answered = _clarify(draft, body.text, lang)
        if answered is not None:
            return answered

    # 3. Extract.
    extraction = _extract(body.text)
    extraction = clarify.mark_low_confidence(extraction, body.text, body.low_confidence_tokens)
    extraction = clarify.mark_unclear_numbers(extraction, body.text)  # never confirm a guessed number
    if extraction.intent is None:
        return TurnResponse(action="repeat", language=lang, say=replies.say("repeat", lang), draft=draft)
    if extraction.intent in QUERY_INTENTS:
        return _answer(extraction, lang, dialog.query_focus(n))

    built = draft_builder.build(
        extraction, body.text, body.stt_provider, draft_id=draft.draft_id if draft else None
    )
    return _respond(built, extraction, lang, store="update" if draft else "put", stt_provider=body.stt_provider)


# ---------------------------------------------------------------------------
# Parser — through the provider router (A3.1)
# ---------------------------------------------------------------------------


def _extract(text: str) -> ExtractionResult:
    customers = repo.list_customers()
    products = repo.list_products()

    def by_rules() -> ExtractionResult:
        return rules.extract(text, customers, products)

    def by_openai() -> ExtractionResult:
        return openai_parser.parse(text, customers, products)

    # With no key the router skips "openai". Any OpenAI error (timeout, bad output) moves to "rules"
    # on the same text, so `parser` says "openai" only when the model output is used (B3.3).
    outcome = providers.run("llm", {"openai": by_openai, "rules": by_rules})
    if outcome.client_side or not isinstance(outcome.value, ExtractionResult):
        return by_rules()
    return outcome.value


def _working(draft: Draft) -> ExtractionResult:
    """The extraction behind an open draft, with every answer and correction so far."""
    recalled = dialog.recall(draft.draft_id)
    if recalled is not None:
        return recalled
    if draft.replaces_id:  # an edit draft: start again from the stored entry, not its old sentence
        original = _original(draft)
        if original is not None:
            return edit_entry.extraction_from_entry(original)
    return _extract(draft.raw_text)


def _original(draft: Draft) -> dict | None:
    """The stored entry an edit draft replaces, or None."""
    if not draft.replaces_id:
        return None
    sk = repo.get_draft_replaces_sk(draft.draft_id)
    item = repo.get_entry_item_by_sk(sk) if sk else None
    if item is None or item.get("id") != draft.replaces_id:
        item = repo.find_entry_item(draft.replaces_id)
    return item


def _as_edit(rebuilt: Draft, draft: Draft) -> Draft:
    """Keep an edit draft an edit draft: `replaces_id` and the preview without the original entry."""
    if not draft.replaces_id:
        return rebuilt
    original = _original(draft)
    if original is None:
        return rebuilt.model_copy(update={"replaces_id": draft.replaces_id})
    return edit_entry.without_original(rebuilt, original)


# ---------------------------------------------------------------------------
# Checks 4 to 9 → reply
# ---------------------------------------------------------------------------


def _respond(
    draft: Draft,
    extraction: ExtractionResult | None,
    lang: str,
    *,
    store: str | None,
    stt_provider: str | None = None,
    error: ErrorDetail | None = None,
    replaces_sk: str | None = None,
) -> TurnResponse:
    if extraction is None:
        extraction = dialog.recall(draft.draft_id)
    decision = dialog.decide(draft, extraction, dialog.retries(draft.draft_id))
    say, candidates = _say(decision, draft, extraction, lang)
    draft = draft.model_copy(update={"say": say})
    if store == "put":
        repo.put_draft(draft, raw_text=draft.raw_text, stt_provider=stt_provider, replaces_sk=replaces_sk)
    elif store == "update":
        repo.update_draft(draft)
    if extraction is not None:
        dialog.remember(draft.draft_id, extraction)
    if decision.action in {"ask", "choose"} and decision.ask_field:
        dialog.note_ask(draft.draft_id, decision.ask_field)
    return TurnResponse(
        action=decision.action,
        language=lang,
        say=say,
        draft=draft,
        ask_field=decision.ask_field,
        candidates=candidates,
        error=error,
    )


def _rebuild(draft: Draft, extraction: ExtractionResult, lang: str, *, corrected: bool = False) -> TurnResponse:
    """The draft again from a changed extraction: same id, same raw text, new amounts."""
    rebuilt = draft_builder.build(extraction, draft.raw_text, draft.stt_provider, draft_id=draft.draft_id)
    rebuilt = rebuilt.model_copy(update={"corrected": draft.corrected or corrected})
    rebuilt = _as_edit(rebuilt, draft)
    return _respond(rebuilt, extraction, lang, store="update")


def _say(decision: dialog.Decision, draft: Draft, extraction: ExtractionResult | None, lang: str):
    candidates: list[Candidate] = []
    if decision.action == "confirm":
        left = None
        if decision.low_stock is not None:
            c = decision.low_stock
            left = (max(c.before, 0), c.unit)
        stored = repo.get_customer(draft.customer.id) if draft.customer else None
        return replies.confirm(draft, low_stock=left, aliases=stored.aliases if stored else ()), candidates
    if decision.action == "choose":
        for cid in decision.candidates:
            customer = repo.get_customer(cid)
            if customer is not None:
                candidates.append(Candidate(id=customer.id, name=customer.name))
        return replies.choose([c.name for c in candidates], lang), candidates
    if decision.action == "new_customer":
        name = extraction.customer.text if extraction and extraction.customer else ""
        return replies.say("new_customer", lang, name=name), candidates
    if decision.action == "open_field_for_typing":
        return replies.say("open_field_for_typing", lang), candidates
    return _question(decision.ask_field or "", draft, extraction, lang), candidates


def _alt_amount(raw_text: str, paise: int | None) -> int | None:
    """The other reading of a doubtful amount ("saadhi aath so": ₹850 or ₹60; "450 ke 850"), in paise."""
    if paise is None:
        return None
    return clarify.number_doubt(raw_text, paise)[1]


def _question(field: str, draft: Draft, extraction: ExtractionResult | None, lang: str) -> str:
    name = draft.customer.name if draft.customer else (
        extraction.customer.text if extraction and extraction.customer else None
    )
    if field.startswith("pack_size:"):
        _, pid, unit = (field.split(":") + ["", ""])[:3]
        product = repo.get_product(pid)
        base = product.base_unit if product else None
        return replies.ask(field, lang, product=replies.product_word(pid, lang), unit=unit, base_unit=base)
    if field.startswith("price:"):
        pid = field.split(":", 1)[1]
        product = repo.get_product(pid)
        return replies.ask(field, lang, product=replies.product_word(pid, lang, product.name if product else None))
    if field.startswith("items[") and extraction is not None:
        i = int(field[6 : field.index("]")])
        item = extraction.items[i] if i < len(extraction.items) else None
        word = replies.product_word(item.product_id, lang, item.text) if item else ""
        uncertain = field in draft.uncertain
        return replies.ask(field, lang, product=word, amount_paise=item.qty if uncertain and item else None)
    if field == "payment.amount_paise" and extraction and extraction.payment:
        paise = extraction.payment.amount_paise
        return replies.ask(field, lang, amount_paise=paise, alt_paise=_alt_amount(draft.raw_text, paise))
    if field == "amount" and field in draft.uncertain:
        # The spoken total disagrees with qty × rate by more than 10%: read the spoken one back.
        stated = extraction.stated_total_paise if extraction else None
        if stated is None and extraction and extraction.payment:
            stated = extraction.payment.amount_paise
        if stated is not None:
            return replies.ask("payment.amount_paise", lang, amount_paise=stated)
    stored = repo.get_customer(draft.customer.id) if draft.customer else None
    return replies.ask(field, lang, customer=name, customer_aliases=stored.aliases if stored else ())


# ---------------------------------------------------------------------------
# B3.1 — the answer to the question the card asked
# ---------------------------------------------------------------------------


def _clarify(draft: Draft, text: str, lang: str) -> TurnResponse | None:
    """Fill the asked field from `text`. None when `text` does not answer it (it is then a new sentence)."""
    working = _working(draft)
    decision = dialog.decide(draft, working, dialog.retries(draft.draft_id))
    field = decision.ask_field
    if decision.action not in ASKING or not field:
        return None
    customers, products = repo.list_customers(), repo.list_products()

    # A full sentence with its own known customer starts a new entry on the same card.
    if field != "customer":
        said = rules_parser.parse(text, customers, products)
        if said.intent is not None and said.customer is not None and said.customer.match_id:
            return None

    if field.startswith("pack_size:"):
        _, pid, unit = field.split(":")
        product = repo.get_product(pid)
        base = clarify.pack_size_answer(text, product) if product else None
        if not base:
            return None
        repo.save_pack_size(pid, unit, base)  # "1 bori chokha ketla kilo?" → "25" → saved for next time
        return _rebuild(draft, working, lang)

    pool = None
    if decision.action == "choose":
        pool = [c for c in (repo.get_customer(cid) for cid in decision.candidates) if c is not None]
    changed = clarify.answer(field, text, working, customers, products, pool)
    if changed is None:
        return None
    return _rebuild(draft, changed, lang)


def _create_customer(name: str) -> ExtractedCustomer:
    """A new customer after its own yes. The id comes from the romanized first name."""
    first = name.split()[0] if name.split() else "customer"
    slug = re.sub(r"[^a-z0-9]+", "_", romanize(first.lower())).strip("_") or "customer"
    existing = {c.id for c in repo.list_customers()}
    cid, k = f"c_{slug}", 2
    while cid in existing:
        cid, k = f"c_{slug}_{k}", k + 1
    aliases = list(dict.fromkeys([name.lower(), first.lower()]))
    created = repo.create_customer(cid, name, aliases)
    return ExtractedCustomer(text=name, match_id=created.id, candidates=[created.id], confidence=0.95)


# ---------------------------------------------------------------------------
# B3.2 — corrections
# ---------------------------------------------------------------------------


def _correct(draft: Draft, rest: str, lang: str) -> TurnResponse:
    working = _working(draft)
    found = clarify.correction(rest, working, repo.list_customers(), repo.list_products())
    if found is None:
        return TurnResponse(action="ask", language=lang, say=replies.say("ask.reject", lang), draft=draft)
    changed, _fields = found
    return _rebuild(draft, changed, lang, corrected=True)


class EditRequest(BaseModel):
    """A tap on the card: one field id and its value.

    field: customer | payment.amount_paise | payment.mode | items[i].qty | items[i].unit |
           items[i].product_id | pack_size:<product>:<unit>
    value: a customer id or name; paise (int); cash/upi; a count (int); a unit; a product id;
           for a pack size, the count in the product's sale unit ("25" kilo per bori).
    """

    model_config = ConfigDict(extra="forbid")

    field: str
    value: int | str


@router.post("/drafts/{draft_id}/edit", response_model=TurnResponse)
def edit_draft(draft_id: str, body: EditRequest) -> TurnResponse:
    draft = repo.get_draft(draft_id)
    if draft is None:
        raise NotFoundError(f"Draft {draft_id} not found or expired")
    lang = draft.language or "gu-Latn"
    working = _working(draft)
    field, value = body.field.strip(), body.value
    try:
        if field.startswith("pack_size:"):
            _, pid, unit = (field.split(":") + ["", ""])[:3]
            product = repo.get_product(pid)
            if product is None:
                raise ValueError(f"no product {pid}")
            base = clarify.pack_size_answer(str(value), product)
            if not base:
                raise ValueError("a pack size needs a number")
            repo.save_pack_size(pid, unit, base)
            return _rebuild(draft, working, lang)
        value = _typed(field, value)
        changed = clarify.set_field(working, field, value)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None
    # A change to a value the card showed is a correction; filling a missing one is not.
    corrected = field not in draft.missing and not (field == "customer" and draft.customer is None)
    return _rebuild(draft, changed, lang, corrected=corrected)


def _typed(field: str, value: int | str) -> Any:
    if field == "customer":
        stored = repo.get_customer(str(value))
        if stored is not None:
            return ExtractedCustomer(text=stored.name, match_id=stored.id, candidates=[stored.id], confidence=1.0)
        found = clarify.read_customer(str(value), repo.list_customers())
        if found is None:
            return ExtractedCustomer(text=clarify.new_customer_name(str(value)), confidence=0.6)
        return found
    if field.endswith(".product_id"):
        if repo.get_product(str(value)) is None:
            entry = lexicon.lookup(str(value))
            if entry is None or entry.kind != "product":
                raise ValueError(f"no product {value}")
            return entry.id
        return str(value)
    if field.endswith(".unit"):
        entry = lexicon.lookup(str(value))
        if entry is None or entry.kind != "unit":
            raise ValueError(f"no unit {value}")
        return entry.id
    if field in {"payment.amount_paise", "amount"} or field.endswith(".qty"):
        if isinstance(value, str):
            value = value.strip()
            if not value.isdigit():
                raise ValueError("a whole number is needed")
            value = int(value)
        return value
    return value


@router.post("/entries/{entry_id}/draft", response_model=TurnResponse)
def entry_draft(entry_id: str, body: EntryRef) -> TurnResponse:
    """Open a saved entry as an edit draft: the confirm card with every chip, `replaces_id` set.

    404 not_found (no such entry), 409 already_reversed (a reversal, or already undone or edited),
    409 not_editable (a stock adjustment). Saving the draft (POST /api/commit or "haan") replaces
    the entry: `ledger.commit.correct`.
    """
    item = repo.get_entry_item(entry_id, body.ts)
    if item is None:
        raise NotFoundError(f"Entry {entry_id} not found")
    ledger.check_editable(item)
    extraction = edit_entry.extraction_from_entry(item)
    draft = draft_builder.build(extraction, item["rawText"], "typed")
    draft = edit_entry.without_original(draft, item)
    lang = item.get("language") if item.get("language") in replies.FORMS else "gu-Latn"
    return _respond(draft, extraction, lang, store="put", stt_provider="typed", replaces_sk=item["SK"])


# ---------------------------------------------------------------------------
# Queries — no write
# ---------------------------------------------------------------------------


def _answer(extraction: ExtractionResult, lang: str, focus: str | None = None) -> TurnResponse:
    """B4.1: read Person A's numbers, never write; say them; return them for the card."""
    goods_sold = focus == "sold" and (extraction.intent == "query_day" or not extraction.items)
    if goods_sold:
        return _sold_today(lang)

    if extraction.intent == "query_day":
        day = totals.get_day_summary()
        say = replies.day_answer(day, lang, focus)
        return TurnResponse(action="answer", language=lang, say=say,
                            answer={"kind": "day", "focus": focus, **day.model_dump()})

    if extraction.intent == "query_stock":
        rows, parts = [], []
        for item in extraction.items:
            product = repo.get_product(item.product_id) if item.product_id else None
            if product is None:
                continue
            per = product.pack_units.get(product.unit) or 1
            qty = product.stock_base // per
            left = replies.qty_unit(qty, product.unit, lang)
            parts.append(replies.say("answer.stock", lang, product=replies.product_word(product.id, lang), left=left))
            rows.append({"product_id": product.id, "name": product.name, "qty": qty, "unit": product.unit,
                         "stock_base": product.stock_base, "low": product.low})
        if not rows:
            return TurnResponse(action="ask", language=lang, ask_field="items", say=replies.ask("items", lang))
        return TurnResponse(action="answer", language=lang, say=" ".join(parts), answer={"kind": "stock", "products": rows})

    return _balance(extraction, lang)


def _last_payment(customer_id: str):
    """(entry, paise paid) of the customer's last payment, or None. Undone entries do not count."""
    entries = repo.list_customer_entries(customer_id)  # newest first
    undone = {e.reverses_id for e in entries if e.reverses_id}
    for e in entries:
        if e.type == "reversal" or e.id in undone or e.type not in {"payment", "mixed"}:
            continue
        cash_sales = sum(i.amount_paise for i in e.items if i.kind == "cash_sale")
        paid = e.cash_paise - cash_sales
        if paid > 0:
            return e, paid
    return None


def _advice(text: str, lang: str) -> TurnResponse:
    """B4.4: the balance and the last payment, then "Aa nirnay tamaro chhe." No recommendation."""
    found = clarify.read_customer(text, repo.list_customers())
    if found is not None and not found.match_id and found.candidates:
        cands = [c for c in (repo.get_customer(cid) for cid in found.candidates) if c is not None]
        if cands:
            return TurnResponse(action="choose", language=lang, ask_field="customer",
                                candidates=[Candidate(id=c.id, name=c.name) for c in cands],
                                say=f"{replies.say('advice.refuse', lang)} {replies.choose([c.name for c in cands], lang)}")
    stored = repo.get_customer(found.match_id) if found is not None and found.match_id else None
    if stored is None:
        return TurnResponse(action="answer", language=lang, say=replies.advice_answer(lang),
                            answer={"kind": "advice", "customer_id": None})
    last = _last_payment(stored.id)
    days = paid = date = None
    if last is not None:
        entry, paid = last
        tz = ZoneInfo(get_settings().shop_timezone)
        day = entry.ts.astimezone(tz).date()
        days = (Date.fromisoformat(totals.today()) - day).days
        date = day.isoformat()
    say = replies.advice_answer(lang, stored.name, stored.balance_paise, stored.aliases, days, paid)
    return TurnResponse(
        action="answer",
        language=lang,
        say=say,
        answer={"kind": "advice", "customer_id": stored.id, "name": stored.name,
                "balance_paise": stored.balance_paise, "last_payment_date": date, "last_payment_paise": paid},
    )


def _sold_today(lang: str) -> TurnResponse:
    """ "Aaje ketlo maal vechayo?" — the goods sold today, from the day summary's stock changes."""
    day = totals.get_day_summary()
    rows, spoken = [], []
    for change in day.stock_changes:
        if change.sold_base <= 0:
            continue
        product = repo.get_product(change.product_id)
        unit = product.unit if product else change.base_unit
        per = product.pack_units.get(unit) if product else None
        qty = replies.stock_qty(change.sold_base, unit, per, change.base_unit, lang)
        spoken.append((change.product_id, qty))
        rows.append({"product_id": change.product_id, "name": change.name, "sold_base": change.sold_base,
                     "base_unit": change.base_unit, "qty_text": qty})
    return TurnResponse(action="answer", language=lang, say=replies.sold_answer(spoken, lang),
                        answer={"kind": "sold", "date": day.date, "products": rows})


def _balance(extraction: ExtractionResult, lang: str) -> TurnResponse:
    customer = extraction.customer
    if customer is None:
        return TurnResponse(action="ask", language=lang, ask_field="customer", say=replies.ask("customer", lang))
    if customer.match_id is None:
        found = [c for c in (repo.get_customer(cid) for cid in customer.candidates) if c is not None]
        if not found:
            return TurnResponse(action="ask", language=lang, ask_field="customer", say=replies.ask("customer", lang))
        cands = [Candidate(id=c.id, name=c.name) for c in found]
        return TurnResponse(action="choose", language=lang, ask_field="customer", candidates=cands,
                            say=replies.choose([c.name for c in found], lang))
    stored = repo.get_customer(customer.match_id)
    if stored is None:
        return TurnResponse(action="ask", language=lang, ask_field="customer", say=replies.ask("customer", lang))
    return TurnResponse(
        action="answer",
        language=lang,
        say=replies.balance_answer(stored.name, stored.balance_paise, lang, stored.aliases),
        answer={"kind": "balance", "customer_id": stored.id, "name": stored.name, "balance_paise": stored.balance_paise},
    )


# ---------------------------------------------------------------------------
# Global intents (B2.6)
# ---------------------------------------------------------------------------


def _global(intent: str, body: TurnRequest, draft: Draft | None, lang: str) -> TurnResponse:
    if intent == "undo_last":
        return _undo(body, lang)
    if draft is None:
        if body.draft_id:  # the card points at a draft that expired
            return _error("repeat", "error.expired", "not_found", lang)
        if intent == "cancel":
            return TurnResponse(action="cancelled", language=lang, say=replies.say("cancelled", lang))
        if intent == "confirm":
            return _error("repeat", "error.nothing_to_confirm", "not_found", lang)
        return TurnResponse(action="repeat", language=lang, say=replies.say("repeat", lang))

    if intent == "cancel":
        repo.delete_draft(draft.draft_id)
        dialog.forget(draft.draft_id)
        return TurnResponse(action="cancelled", language=lang, say=replies.say("cancelled", lang))
    if intent == "reject":
        working = _working(draft)
        decision = dialog.decide(draft, working, dialog.retries(draft.draft_id))
        if decision.action == "new_customer":
            # "Navo customer banavu?" → "na": ask who it is instead.
            missing = list(dict.fromkeys(["customer", *working.missing]))
            unc = [u for u in working.uncertain if u != "customer"]
            return _rebuild(draft, working.model_copy(update={"customer": None, "missing": missing, "uncertain": unc}), lang)
        # A bare "na" asks what to change; "na, 850 hata" is a correction (handled before this).
        return TurnResponse(action="ask", language=lang, say=replies.say("ask.reject", lang), draft=draft)
    if intent == "repeat":
        decision = dialog.decide(draft, dialog.recall(draft.draft_id), dialog.retries(draft.draft_id))
        return TurnResponse(action=decision.action, language=lang, say=draft.say, draft=draft,
                            ask_field=decision.ask_field)
    return _confirm(body, draft, lang)


def _confirm(body: TurnRequest, draft: Draft, lang: str) -> TurnResponse:
    # The dialog decides if the draft is ready, never the confirmation word.
    working = _working(draft)
    decision = dialog.decide(draft, working, dialog.retries(draft.draft_id))
    if decision.action == "new_customer":
        # A new customer needs its own yes — this is it. The entry needs one more yes after the card.
        name = clarify.new_customer_name(working.customer.text if working.customer else "")
        return _rebuild(draft, clarify.set_field(working, "customer", _create_customer(name)), lang)
    if decision.action == "ask" and decision.ask_field in draft.uncertain:
        # "Tame ₹450 kidhu?" → "haan": keep the value, then the full read-back.
        return _rebuild(draft, clarify.accept(working, decision.ask_field), lang)
    if decision.action != "confirm":
        return _respond(draft, working, lang, store=None)
    try:
        if draft.replaces_id:
            entry = ledger.correct_draft(draft, body.text, body.source)
        else:
            entry = ledger.commit(draft, body.text, body.source)
    except DuplicateError:
        repo.delete_draft(draft.draft_id)
        dialog.forget(draft.draft_id)
        return _error("cancelled", "error.duplicate", "duplicate", lang)
    except ConflictError:
        # The balance or the stock changed after the draft: build it again from the working extraction.
        if working.intent not in draft_builder.ENTRY_INTENTS:
            return _error("repeat", "error.conflict", "conflict", lang)
        rebuilt = draft_builder.build(working, draft.raw_text, draft.stt_provider, draft_id=draft.draft_id)
        rebuilt = rebuilt.model_copy(update={"corrected": draft.corrected})
        rebuilt = _as_edit(rebuilt, draft)
        replaces_sk = repo.get_draft_replaces_sk(draft.draft_id) if draft.replaces_id else None
        repo.delete_draft(draft.draft_id)
        return _respond(rebuilt, working, lang, store="put", stt_provider=draft.stt_provider,
                        error=ErrorDetail(code="conflict", message=replies.say("error.conflict", lang)),
                        replaces_sk=replaces_sk)
    except (MissingFieldsError, NotConfirmedError):
        return _respond(draft, working, lang, store=None)
    except UndoNotAllowedError as exc:
        # An edit of an entry that was undone or edited meanwhile: this draft can never be saved.
        repo.delete_draft(draft.draft_id)
        dialog.forget(draft.draft_id)
        return _error("cancelled", f"error.{exc.code}", exc.code, lang)
    except KhataError as exc:
        return _error("repeat", "error.expired", exc.code, lang)

    dialog.forget(draft.draft_id)
    customer = repo.get_customer(entry.customer_id) if entry.customer_id else None
    say = replies.saved(lang, customer.name if customer else None, customer.balance_paise if customer else None,
                        customer.aliases if customer else ())
    return TurnResponse(action="saved", language=lang, say=say, entry=entry)


def _undo(body: TurnRequest, lang: str) -> TurnResponse:
    try:
        entry = ledger.undo_last(body.text, body.source)
    except UndoNotAllowedError as exc:
        return _error("answer", f"error.{exc.code}", exc.code, lang)
    except KhataError as exc:
        return _error("answer", "error.conflict", exc.code, lang)
    customer = repo.get_customer(entry.customer_id) if entry.customer_id else None
    say = replies.say("undone", lang)
    if customer is not None:
        say = f"{say} {replies.balance_answer(customer.name, customer.balance_paise, lang, customer.aliases)}"
    return TurnResponse(action="undone", language=lang, say=say, entry=entry)


def _error(action: str, key: str, code: str, lang: str) -> TurnResponse:
    say = replies.say(key, lang)
    return TurnResponse(action=action, language=lang, say=say, error=ErrorDetail(code=code, message=say))


# ---------------------------------------------------------------------------
# Language (PLAN.md section 6.5)
# ---------------------------------------------------------------------------


def _is_short(n: Normalized) -> bool:
    """A short answer: "haan", a number, a name — or any global phrase ("haan ji, save karo")."""
    return len(dialog.meaningful(n)) <= SHORT_ANSWER or lexicon.global_intent(n.tokens) is not None


def _language(n: Normalized, draft: Draft | None, hint: str | None = None) -> str:
    """Reply in the language of the last full sentence (B4.2, PLAN.md section 6.5).

    A full sentence sets the session language. A short answer keeps the open draft's language, else
    the session's, else a `language_hint` that names one of the four forms.
    """
    if not n.tokens or _is_short(n):
        for lang in (draft.language if draft else None, dialog.session_language(), hint):
            if lang in replies.FORMS:
                return lang
        return n.language
    dialog.note_language(n.language)
    return n.language
