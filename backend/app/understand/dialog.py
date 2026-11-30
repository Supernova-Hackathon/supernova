"""The dialog order (task B2.3) — deterministic. The model never decides whether a draft is ready.

PLAN.md section 6.3. After each utterance the checks run in this order, and the order never changes:

    1. empty or noise            → repeat (no draft)
    2. global intent             → confirm / reject / repeat / cancel / undo_last, then stop
    3. extract                   → the parser (rules, or OpenAI when keyed)
    4. missing fields            → ask the first one only
    5. ambiguous customer        → choose
    6. unknown customer          → new_customer
    7. uncertain value           → ask
    8. stock would go below zero → confirm, with the warning
    9. all clear                 → confirm

Checks 1 and 2 are `is_noise` and `lexicon.global_intent`. The route runs check 3. `decide` runs
checks 4 to 9 on a built draft. Every function here is pure: no storage, no network.
A field asked twice already opens on the card for typing instead of a third question.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field

from app.contracts.models import Draft, ExtractionResult, StockChange

from .normalize import Normalized

CHECKS = (
    "noise",
    "global_intent",
    "extract",
    "missing",
    "ambiguous_customer",
    "unknown_customer",
    "uncertain",
    "stock_below_zero",
    "confirm",
)

MIN_STT_CONFIDENCE = 0.5
MAX_ASKS = 2  # spoken questions per field; then the field opens for typing

# Sounds that carry no meaning. A one-letter Latin token ("e", "a") is not meaningful either.
FILLERS = frozenset({"hmm", "hm", "hmmm", "umm", "um", "uh", "uhh", "ah", "aa", "er", "erm", "mm", "oh"})


@dataclass
class Decision:
    action: str  # repeat | ask | choose | new_customer | confirm | open_field_for_typing
    ask_field: str | None = None
    candidates: list[str] = field(default_factory=list)  # customer ids for `choose`
    low_stock: StockChange | None = None  # check 8: the first product that would go below zero


# ---------------------------------------------------------------------------
# Check 1
# ---------------------------------------------------------------------------


def meaningful(n: Normalized) -> list[str]:
    return [r for r, t in zip(n.roman, n.tokens) if r not in FILLERS and (len(r) >= 2 or r.isdigit() or not t.isascii())]


def gate_confidence(stt_provider: str | None, stt_confidence: float | None) -> float | None:
    """The confidence that check 1 may judge: browser speech only.

    Browser speech reports one confidence for the whole sentence, which is what the 0.5 rule was made
    for. OpenAI's is the average certainty of its tokens. Gujarati and Devanagari split into many small
    tokens, and the same spoken word could be written in three scripts, so that average falls under 0.5
    on a correct sentence: "રમેશભાઈ પાંચસો રૂપિયા લાવ્યો." was thrown away as noise and the
    shopkeeper heard "farithi bolo". For OpenAI the other guards remain: an empty or meaningless
    transcript is still repeated (no intent), and an unsure number is still asked, never guessed
    (low_confidence_tokens, B3.1 / B5.3).
    """
    return stt_confidence if stt_provider == "browser" else None


def is_noise(n: Normalized, stt_confidence: float | None = None, has_draft: bool = False) -> bool:
    """Blank, fewer than 2 meaningful tokens, or STT confidence below 0.5.

    With a draft open, one token is enough: "haan", "450" or a name answers the card.
    """
    if not n.tokens:
        return True
    if stt_confidence is not None and stt_confidence < MIN_STT_CONFIDENCE:
        return True
    return len(meaningful(n)) < (1 if has_draft else 2)


# ---------------------------------------------------------------------------
# Queries (B4.1): what a "today" question asks for. Read from the words, so both parsers agree.
# ---------------------------------------------------------------------------

_FOCUS = {
    "sold": {"vechayo", "vechaayo", "vechayu", "vechaayu", "vechai", "vechyo", "maal", "sold", "bikya", "bika",
             "bikaa", "biki", "bike"},
    "cash": {"cash", "rokda", "rokdaa", "rokad", "nakad", "nagad", "kesh"},
    "upi": {"upi", "gpay", "googlepay", "phonepe", "paytm", "online"},
    "credit": {"udhaar", "credit"},
}


def query_focus(n: Normalized) -> str | None:
    """`sold`, `cash`, `upi` or `credit` when a day question asks for one thing; None for the whole day."""
    words = set(n.roman) | set(n.tokens)
    for focus in ("sold", "cash", "upi", "credit"):
        if words & _FOCUS[focus]:
            return focus
    return None


# ---------------------------------------------------------------------------
# No credit advice (B4.4, PLAN.md section 9 rule 7) — before either parser runs
# ---------------------------------------------------------------------------

_CREDIT = {"udhaar", "credit"}
# "should I give / give or not": a question about the decision, not a statement of what happened
_DECIDE_VERBS = {"aapu", "aapun", "apu", "aapvu", "devu", "deu", "dun", "doon", "daun", "dau", "denaa", "dena"}
_MODALS = {"joie", "joiye", "joiae", "joia", "chahiye", "chaahie", "chaahiye", "chahie", "should"}
_OR_NOT = {("ke", "nahi"), ("ke", "nahin"), ("ki", "nahi"), ("ki", "nahin"), ("ya", "nahi"), ("ya", "nahin"), ("or", "not")}


def is_credit_advice(n: Normalized) -> bool:
    """ "Ramesh ne udhaar aapu ke nahi?" / "क्या रमेश को उधार दूं?" / "Should I give Ramesh credit?"

    A credit word with a decision word. "Ramesh ne udhaar aapyu" (it happened) is not a question.
    """
    words = set(n.roman)
    if not words & _CREDIT:
        return False
    pairs = set(zip(n.roman, n.roman[1:]))
    return bool(words & _MODALS or words & _DECIDE_VERBS or pairs & _OR_NOT)


# ---------------------------------------------------------------------------
# Checks 4 to 9
# ---------------------------------------------------------------------------


def _asked(field_name: str, action: str, retries: dict[str, int], **kw) -> Decision:
    if retries.get(field_name, 0) >= MAX_ASKS:
        return Decision("open_field_for_typing", ask_field=field_name)
    return Decision(action, ask_field=field_name, **kw)


def decide(draft: Draft, extraction: ExtractionResult | None = None, retries: dict[str, int] | None = None) -> Decision:
    """Checks 4 to 9 on a built draft. `extraction` carries the customer candidates (checks 5 and 6)."""
    retries = retries or {}
    customer = extraction.customer if extraction else None

    # 4. Missing fields: the first one only. One question per turn.
    if draft.missing:
        return _asked(draft.missing[0], "ask", retries)

    # 5. Ambiguous customer: never pick one.
    if draft.customer is None and customer is not None and customer.match_id is None and customer.candidates:
        return _asked("customer", "choose", retries, candidates=list(customer.candidates))

    # 6. Unknown customer: a new customer needs its own yes.
    if draft.customer is None and customer is not None and customer.match_id is None:
        return Decision("new_customer", ask_field="customer")

    # 7. Uncertain value.
    uncertain = [u for u in draft.uncertain if u != "customer" or draft.customer is None]
    if uncertain:
        return _asked(uncertain[0], "ask", retries)

    # An entry needs a line. A sale with every item unreadable lands here.
    if not draft.lines:
        return _asked("items", "ask", retries)

    # 8. Stock would go below zero: warn, but allow the save.
    low = next((c for c in draft.stock_changes if c.after < 0), None)
    if low is not None:
        return Decision("confirm", low_stock=low)

    # 9. All clear.
    return Decision("confirm")


# ---------------------------------------------------------------------------
# Per-draft memory: retry counts and the working extraction (in memory; a draft lives 15 minutes)
# ---------------------------------------------------------------------------

_lock = threading.Lock()
_retries: dict[str, dict[str, int]] = {}
# The working extraction of each open draft: what the answers and corrections change (B3.1, B3.2).
# Lost on a restart; the route then parses the draft's raw text again.
_extractions: dict[str, ExtractionResult] = {}


# The session language (B4.2): the language of the last full sentence. One demo shop, no login, so
# one value for the shop. A short answer ("haan", "450", a name) never changes it.
_session: dict[str, str | None] = {"language": None}


def session_language() -> str | None:
    with _lock:
        return _session["language"]


def note_language(language: str) -> None:
    with _lock:
        _session["language"] = language


def remember(draft_id: str, extraction: ExtractionResult) -> None:
    with _lock:
        _extractions[draft_id] = extraction


def recall(draft_id: str) -> ExtractionResult | None:
    with _lock:
        return _extractions.get(draft_id)


def retries(draft_id: str) -> dict[str, int]:
    with _lock:
        return dict(_retries.get(draft_id, {}))


def note_ask(draft_id: str, field_name: str) -> None:
    with _lock:
        counts = _retries.setdefault(draft_id, {})
        counts[field_name] = counts.get(field_name, 0) + 1


def forget(draft_id: str) -> None:
    with _lock:
        _retries.pop(draft_id, None)
        _extractions.pop(draft_id, None)


def reset() -> None:
    """Tests only."""
    with _lock:
        _retries.clear()
        _extractions.clear()
        _session["language"] = None
