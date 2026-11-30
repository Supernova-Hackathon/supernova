"""Customer and product matcher (task B1.5). Never picks silently.

    status  | when                                            | candidates
    match   | one best score >= 85, the next is > 5 below     | every candidate >= 85
    ambiguous | the top two are both >= 85 and within 5      | every candidate >= 85
    low     | the best score is 70–84                         | every candidate >= 70
    unknown | no score >= 70                                  | []

The dialog (B2.4) decides what to ask for `ambiguous`, `low` and `unknown`.
Names are compared romanized and without honorifics, so `રમેશભાઈ` matches `Ramesh Bhai`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable

from rapidfuzz import fuzz

from . import lexicon
from .normalize import strip_honorifics

MATCH_AT = 85
LOW_AT = 70
TIE_WITHIN = 5
MIN_FUZZY_PRODUCT = 4  # letters; an exact alias of any length still matches


@dataclass(frozen=True)
class Candidate:
    id: str
    score: int


@dataclass
class MatchResult:
    status: str  # match | ambiguous | low | unknown
    candidates: list[Candidate] = field(default_factory=list)

    @property
    def id(self) -> str | None:
        """The matched id, only when the status is `match`."""
        return self.candidates[0].id if self.status == "match" else None


def _get(obj: Any, name: str, default: Any = None) -> Any:
    return obj.get(name, default) if isinstance(obj, dict) else getattr(obj, name, default)


def _score(a: str, b: str) -> int:
    if not a or not b:
        return 0
    return int(round(fuzz.WRatio(a, b)))


def _decide(scores: dict[str, int]) -> MatchResult:
    ranked = sorted((Candidate(i, s) for i, s in scores.items()), key=lambda c: (-c.score, c.id))
    strong = [c for c in ranked if c.score >= MATCH_AT]
    if strong:
        if len(strong) >= 2 and strong[0].score - strong[1].score <= TIE_WITHIN:
            return MatchResult("ambiguous", strong)
        return MatchResult("match", strong)
    weak = [c for c in ranked if c.score >= LOW_AT]
    if weak:
        return MatchResult("low", weak)
    return MatchResult("unknown", [])


def match_customer(spoken: str, customers: Iterable[Any]) -> MatchResult:
    """`customers`: dicts or objects with `id`, `name` and optional `aliases`."""
    said = strip_honorifics(spoken)
    scores: dict[str, int] = {}
    first_names: dict[str, set[str]] = {}  # customer id → first names of its name and aliases
    for c in customers:
        names = [_get(c, "name", "")] + list(_get(c, "aliases", None) or [])
        stripped = [strip_honorifics(n) for n in names]
        scores[_get(c, "id")] = max(_score(said, s) for s in stripped)
        first_names[_get(c, "id")] = {s.split()[0] for s in stripped if s.split()}
    # Only a first name, and two customers have it ("Ramesh" with Ramesh Bhai and Ramesh Shah): an
    # alias "ramesh" on one of them must not decide it. Ask, never pick (PLAN.md section 12).
    if said and len(said.split()) == 1:
        sharing = sorted(cid for cid, firsts in first_names.items() if said in firsts)
        if len(sharing) >= 2:
            return MatchResult("ambiguous", [Candidate(cid, max(scores[cid], MATCH_AT)) for cid in sharing])
    return _decide(scores)


def match_product(spoken: str) -> MatchResult:
    """Exact lexicon hit first; otherwise a fuzzy match over the product aliases."""
    entry = lexicon.lookup(spoken)
    if entry and entry.kind == "product":
        return MatchResult("match", [Candidate(entry.id, 100)])
    said = lexicon.key(spoken)
    if len(said) < MIN_FUZZY_PRODUCT:
        return MatchResult("unknown", [])  # too short to be a spelling slip ("kar", "ka")
    # Whole-word similarity, not WRatio: WRatio scores a short word that is *part of* an alias, so a
    # common verb became a product — "karo" (do) scored 77 and "kar" 90 against "sakar" (sugar), and
    # "Amit bhai ka 1000 rupiya jama karo" turned into a credit sale of sugar. A product slip is a
    # whole word ("biskitt", "shakkarr"); a customer name keeps WRatio ("Ramesh" in "Ramesh Patel").
    scores = {
        pid: max(_word_score(said, a) for a in names)
        for pid, names in lexicon.aliases("product").items()
    }
    return _decide(scores)


def _word_score(a: str, b: str) -> int:
    if not a or not b:
        return 0
    return int(round(fuzz.ratio(a, b)))
