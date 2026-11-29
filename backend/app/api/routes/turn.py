"""POST /api/turn — one turn from text (tasks B2.5 and B2.6). Person B owns this file.

normalize → (1) noise → (2) global intent → (3) parser → draft builder → (4–9) dialog → reply.

A turn never writes a ledger entry, except a confirmation of an open, complete draft: that calls
`ledger.commit.commit` (work-orders section 5.6) and speaks the stored result.
"""

from __future__ import annotations

from fastapi import APIRouter

from app.contracts.errors import (
    ConflictError,
    DuplicateError,
    KhataError,
    MissingFieldsError,
    NotConfirmedError,
    UndoNotAllowedError,
)
from app.contracts.models import (
    Candidate,
    Draft,
    ErrorDetail,
    ExtractionResult,
    TurnRequest,
    TurnResponse,
)
from app.ledger import commit as ledger
from app.ledger import repo, totals
from app.providers import router as providers
from app.providers.llm import rules
from app.understand import dialog, draft_builder, lexicon, replies
from app.understand.normalize import Normalized, normalize

router = APIRouter(tags=["turn"])

QUERY_INTENTS = {"query_balance", "query_day", "query_stock"}
SHORT_ANSWER = 2  # tokens; a short answer keeps the language of the open draft (PLAN.md section 6.5)


@router.post("/turn", response_model=TurnResponse)
def turn(body: TurnRequest) -> TurnResponse:
    n = normalize(body.text)
    draft = repo.get_draft(body.draft_id) if body.draft_id else None
    lang = _language(n, draft)

    # 1. Empty or noise: never parse it, make no draft.
    # A card that sends a draft id (open or expired) is answering: one word is enough.
    if dialog.is_noise(n, body.stt_confidence, has_draft=bool(body.draft_id)):
        return TurnResponse(action="repeat", language=lang, say=replies.say("repeat", lang), draft=draft)

    # 2. Global intent: handle and stop.
    intent = lexicon.global_intent(n.tokens)
    if intent:
        return _global(intent, body, draft, lang)

    # 3. Extract.
    extraction = _extract(body.text)
    if extraction.intent is None:
        return TurnResponse(action="repeat", language=lang, say=replies.say("repeat", lang), draft=draft)
    if extraction.intent in QUERY_INTENTS:
        return _answer(extraction, lang)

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

    # The OpenAI parser (llm_parser, Block 4) joins `calls` when it exists. Until then a keyed chain
    # reaches "openai" with no call, which the router reports as client-side: the rules answer instead.
    outcome = providers.run("llm", {"rules": by_rules})
    if outcome.client_side or not isinstance(outcome.value, ExtractionResult):
        return by_rules()
    return outcome.value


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
) -> TurnResponse:
    decision = dialog.decide(draft, extraction, dialog.retries(draft.draft_id))
    say, candidates = _say(decision, draft, extraction, lang)
    draft = draft.model_copy(update={"say": say})
    if store == "put":
        repo.put_draft(draft, raw_text=draft.raw_text, stt_provider=stt_provider)
    elif store == "update":
        repo.update_draft(draft)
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


def _say(decision: dialog.Decision, draft: Draft, extraction: ExtractionResult | None, lang: str):
    candidates: list[Candidate] = []
    if decision.action == "confirm":
        left = None
        if decision.low_stock is not None:
            c = decision.low_stock
            left = replies.qty_unit(max(c.before, 0), c.unit, lang)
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


def _question(field: str, draft: Draft, extraction: ExtractionResult | None, lang: str) -> str:
    name = draft.customer.name if draft.customer else (
        extraction.customer.text if extraction and extraction.customer else None
    )
    if field.startswith("pack_size:"):
        _, pid, unit = (field.split(":") + ["", ""])[:3]
        product = repo.get_product(pid)
        base = product.base_unit if product else None
        return replies.ask(field, lang, product=replies.product_word(pid, lang), unit=unit, base_unit=base)
    if field.startswith("items[") and extraction is not None:
        i = int(field[6 : field.index("]")])
        item = extraction.items[i] if i < len(extraction.items) else None
        word = replies.product_word(item.product_id, lang, item.text) if item else ""
        return replies.ask(field, lang, product=word)
    if field == "payment.amount_paise" and extraction and extraction.payment:
        return replies.ask(field, lang, amount_paise=extraction.payment.amount_paise)
    if field == "amount" and field in draft.uncertain:
        # The spoken total disagrees with qty × rate by more than 10%: read the spoken one back.
        stated = extraction.stated_total_paise if extraction else None
        if stated is None and extraction and extraction.payment:
            stated = extraction.payment.amount_paise
        if stated is not None:
            return replies.ask("payment.amount_paise", lang, amount_paise=stated)
    return replies.ask(field, lang, customer=name)


# ---------------------------------------------------------------------------
# Queries — no write
# ---------------------------------------------------------------------------


def _answer(extraction: ExtractionResult, lang: str) -> TurnResponse:
    if extraction.intent == "query_day":
        day = totals.get_day_totals()
        say = replies.say(
            "answer.day", lang,
            cash=replies.money(day.cash_paise), upi=replies.money(day.upi_paise),
            given=replies.money(day.credit_given_paise), collected=replies.money(day.credit_collected_paise),
            count=day.txn_count,
        )
        return TurnResponse(action="answer", language=lang, say=say, answer={"kind": "day", **day.model_dump()})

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

    # query_balance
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
        # B3.2 reads the correction that follows ("na, 850 hata"). A bare "na" asks what to change.
        return TurnResponse(action="ask", language=lang, say=replies.say("ask.reject", lang), draft=draft)
    if intent == "repeat":
        decision = dialog.decide(draft, None, dialog.retries(draft.draft_id))
        return TurnResponse(action=decision.action, language=lang, say=draft.say, draft=draft,
                            ask_field=decision.ask_field)
    return _confirm(body, draft, lang)


def _confirm(body: TurnRequest, draft: Draft, lang: str) -> TurnResponse:
    # The dialog decides if the draft is ready, never the confirmation word.
    decision = dialog.decide(draft, None, dialog.retries(draft.draft_id))
    if decision.action != "confirm":
        return _respond(draft, None, lang, store=None)
    try:
        entry = ledger.commit(draft, body.text, body.source)
    except DuplicateError:
        repo.delete_draft(draft.draft_id)
        dialog.forget(draft.draft_id)
        return _error("cancelled", "error.duplicate", "duplicate", lang)
    except ConflictError:
        # The balance or the stock changed after the draft: build it again from the stored text.
        extraction = _extract(draft.raw_text)
        if extraction.intent not in draft_builder.ENTRY_INTENTS:
            return _error("repeat", "error.conflict", "conflict", lang)
        rebuilt = draft_builder.build(extraction, draft.raw_text, draft.stt_provider, draft_id=draft.draft_id)
        repo.delete_draft(draft.draft_id)
        return _respond(rebuilt, None, lang, store="put", stt_provider=draft.stt_provider,
                        error=ErrorDetail(code="conflict", message=replies.say("error.conflict", lang)))
    except (MissingFieldsError, NotConfirmedError):
        return _respond(draft, None, lang, store=None)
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


def _language(n: Normalized, draft: Draft | None) -> str:
    """Reply in the language of the last full sentence. "haan", "450" or a name keeps the draft's."""
    if draft is not None and draft.language and len(n.tokens) <= SHORT_ANSWER:
        return draft.language
    return n.language
