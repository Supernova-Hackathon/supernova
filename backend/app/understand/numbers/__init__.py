"""Number parser for gu / hi / en, script and romanized (task B1.2).

    >>> parse_value("saadi chaar so")
    450
    >>> parse_value("dodh hazaar")
    1500
    >>> parse_value("ढाई सौ")
    250

`parse(tokens, lang)` finds every number phrase in a token list and returns `NumberHit`s.
Values are integer rupees. Fractions are counted in quarters (integer) so no float is ever made:
`dodh kilo` gives `quarters=6, value=None`. The rule parser turns rupees into paise.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from ..normalize import normalize, romanize
from . import en, gu, hi

_LANG_MODULES = {"gu": gu, "hi": hi, "en": en}


def _build_words() -> dict[str, dict[str, int]]:
    """word → {lang: value}. One word can mean different numbers (`sattar`: gu 17, hi 70)."""
    table: dict[str, dict[str, int]] = {}
    for lang, mod in _LANG_MODULES.items():
        for value, spellings in mod.WORDS.items():
            for word in spellings:
                table.setdefault(word, {})[lang] = value
    return table


WORDS = _build_words()
MULTIPLIERS = {**gu.MULTIPLIERS, **hi.MULTIPLIERS, **en.MULTIPLIERS}
PREFIXES = {**gu.PREFIXES, **hi.PREFIXES}
FRACTIONS = {**gu.FRACTIONS, **hi.FRACTIONS}

# Words that ASR often swaps for another number word. token → the other reading.
CONFUSABLE: dict[str, str] = {
    "saadhi": "saath",  # "saadhi aath so" (850) heard near "saath" (60)
    "saath": "saat",
    "saat": "saath",
    "sath": "saat",
    "sat": "saath",
    "tees": "teen",
}

# Words that only count as numbers when the sentence is not English.
_NOT_IN_ENGLISH = frozenset({"so", "do", "be", "bar", "sat", "ath", "char", "das", "sol", "ter"})

_DIGITS = re.compile(r"^\d+(?:\.\d+)?$")


@dataclass(frozen=True)
class NumberHit:
    value: int | None  # rupees (or plain count); None when the number is not whole (dodh = 1.5)
    quarters: int  # value × 4, always exact
    start: int  # first token index
    end: int  # one past the last token index
    ambiguous: bool = False
    alt: int | None = None  # the other reading when ambiguous

    @staticmethod
    def of(quarters: int, start: int, end: int, ambiguous: bool = False, alt: int | None = None):
        value = quarters // 4 if quarters % 4 == 0 else None
        return NumberHit(value, quarters, start, end, ambiguous, alt)


def _lang_key(lang: str | None) -> str | None:
    if not lang:
        return None
    return {"gu-Gujr": "gu", "gu-Latn": "gu", "gu": "gu", "hi": "hi", "en": "en"}.get(lang, None)


def _word_value(tok: str, lang: str | None) -> tuple[int, bool, int | None] | None:
    """(value, ambiguous, alt) for a 1–99 word, or None."""
    readings = WORDS.get(tok)
    if not readings:
        return None
    if lang == "en" and tok in _NOT_IN_ENGLISH:
        return None
    if lang in readings:
        return readings[lang], False, None
    values = list(dict.fromkeys(readings.values()))  # distinct, gu first
    if len(values) == 1:
        return values[0], False, None
    # No language tells us which reading: take the first (gu, the shop default) and flag it.
    return values[0], True, values[1]


def _digits_quarters(tok: str) -> tuple[int, bool] | None:
    """`450` → (1800, False); `2.5` → (10, False); `2.3` → (8, True) — not a quarter, flagged."""
    if not _DIGITS.match(tok):
        return None
    whole, _, frac = tok.partition(".")
    q = int(whole) * 4
    if not frac or set(frac) == {"0"}:
        return q, False
    quarter = {"25": 1, "5": 2, "50": 2, "75": 3}.get(frac)
    if quarter is None:
        return q, True
    return q + quarter, False


def _known(tok: str) -> bool:
    return tok in WORDS or tok in MULTIPLIERS or tok in PREFIXES or tok in FRACTIONS


def canon(tok: str) -> str:
    """The table form of a token. A script word that the tables do not hold is tried romanized, so
    Hindi words in Gujarati script (`દો` → do) and Gujarati words in Devanagari (`बे` → be) read (B3.5)."""
    if _known(tok) or tok.isascii():
        return tok
    roman = romanize(tok)
    return roman if _known(roman) else tok


def is_number_word(tok: str) -> bool:
    """A number word, multiplier, prefix or fraction in any script (not digits)."""
    return _known(canon(tok))


def _parse_phrase(
    tokens: list[str], i: int, lang: str | None, confusable: bool = True
) -> NumberHit | None:
    """Longest number phrase that starts at token i."""
    start = i
    total = 0  # quarters
    current = 0  # quarters of the group not yet multiplied
    have_current = False
    last_mult: int | None = None
    prefix = 0
    has_prefix = False
    ambiguous = False
    alt_hit: int | None = None
    last_small: int | None = None  # plain value of the last small word, for the English pair rule
    last_was_en_word = False
    n = len(tokens)

    while i < n:
        tok = canon(tokens[i])

        if tok in PREFIXES and not have_current and lang != "en":
            if has_prefix:
                break
            prefix, has_prefix = PREFIXES[tok], True
            if confusable and tok in CONFUSABLE:
                ambiguous = True
            i += 1
            continue

        if tok in MULTIPLIERS and not (tok in _NOT_IN_ENGLISH and lang == "en"):
            mult = MULTIPLIERS[tok]
            if last_mult is not None and mult >= last_mult and not have_current:
                break  # "hazaar hazaar": a new phrase
            if not have_current:
                if total:
                    break
                # "so rupiya" = 100; "savaa so" = 125
                current, have_current = 4 + (prefix if has_prefix else 0), True
            if last_mult is not None and mult >= last_mult:
                break
            total += current * mult
            current, have_current, last_mult = 0, False, mult
            prefix, has_prefix, last_small, last_was_en_word = 0, False, None, False
            i += 1
            continue

        small_q: int | None = None
        word_amb, word_alt = False, None
        is_en_word = False
        if tok in FRACTIONS and not has_prefix:
            small_q = FRACTIONS[tok]
        elif (d := _digits_quarters(tok)) is not None:
            small_q, word_amb = d
        elif (w := _word_value(tok, lang)) is not None:
            value, word_amb, word_alt = w
            small_q = value * 4
            is_en_word = "en" in WORDS.get(tok, {})

        if small_q is None:
            break

        if have_current:
            # Two numbers in a row. English joins them: "twenty five" = 25, "four fifty" = 450.
            if is_en_word and last_was_en_word and last_small is not None and not has_prefix:
                plain = small_q // 4
                if last_small in en.TENS and 1 <= plain <= 9:
                    current += small_q
                    last_small = None
                    i += 1
                    continue
                if 1 <= last_small <= 99 and 10 <= plain <= 99:
                    current = (last_small * 100 + plain) * 4
                    last_small = None
                    i += 1
                    continue
            break

        if last_mult is not None and small_q >= last_mult * 4:
            break  # "hazaar 5000" is two numbers
        current = small_q + (prefix if has_prefix else 0)
        have_current = True
        last_small = small_q // 4 if small_q % 4 == 0 else None
        last_was_en_word = is_en_word
        if word_amb:
            ambiguous = True
            if word_alt is not None:
                alt_hit = word_alt
        if confusable and tok in CONFUSABLE:
            ambiguous = True
        i += 1

    if not have_current and not total:
        return None  # nothing, or a prefix with no number after it
    quarters = total + (current if have_current else 0)
    end = i
    if ambiguous and alt_hit is None:
        alt_hit = _alt_reading(tokens, start, end, lang)
    if alt_hit is not None and alt_hit * 4 == quarters:
        alt_hit = None
    return NumberHit.of(quarters, start, end, ambiguous, alt_hit)


def _alt_reading(tokens: list[str], start: int, end: int, lang: str | None) -> int | None:
    """Re-parse the phrase with the first confusable token swapped for its look-alike."""
    for j in range(start, end):
        if tokens[j] in CONFUSABLE:
            swapped = tokens[:j] + [CONFUSABLE[tokens[j]]] + tokens[j + 1 :]
            hit = _parse_phrase(swapped, start, lang, confusable=False)
            if hit is not None:
                return hit.value
    return None


def parse(tokens: list[str], lang: str | None = None) -> list[NumberHit]:
    """Every number phrase in `tokens` (already normalized), left to right."""
    hits: list[NumberHit] = []
    i = 0
    while i < len(tokens):
        hit = _parse_phrase(tokens, i, _lang_key(lang))
        if hit is None:
            i += 1
            continue
        hits.append(hit)
        i = hit.end
    return hits


def parse_text(text: str) -> list[NumberHit]:
    """Normalize a raw sentence, then parse it."""
    n = normalize(text)
    return parse(n.tokens, n.language)


def parse_value(text: str) -> int | None:
    """The first whole number in a raw sentence, or None."""
    for hit in parse_text(text):
        if hit.value is not None:
            return hit.value
    return None


__all__ = ["NumberHit", "parse", "parse_text", "parse_value"]
