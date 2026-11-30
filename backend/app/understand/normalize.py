"""Text normalizer — the first step of understanding (task B1.1).

Takes one raw sentence (speech in Gujarati script, typed romanized text, Hindi, English or a mix)
and returns tokens that the number parser, lexicon and matcher can read.

    >>> n = normalize("રમેશભાઈએ ૪૫૦ આપ્યા")
    >>> n.tokens
    ['રમેશ', 'ભાઈ', 'એ', '450', 'આપ્યા']
    >>> n.roman
    ['ramesh', 'bhai', 'e', '450', 'aapya']
    >>> n.script
    'gu'

Script tokens stay in script (the lexicon and number tables hold script forms). `roman` gives a
romanized reading of every token for fuzzy matching and logs.
"""

from __future__ import annotations

import re
from collections import Counter
import unicodedata
from dataclasses import dataclass, field

# --- scripts -------------------------------------------------------------------------------------

GUJARATI = (0x0A80, 0x0AFF)
DEVANAGARI = (0x0900, 0x097F)

_DIGITS = str.maketrans(
    "૦૧૨૩૪૫૬૭૮૯०१२३४५६७८९",
    "01234567890123456789",
)

# Nukta is dropped (हज़ार → हजार, डेढ़ → डेढ) and chandrabindu becomes anusvara (पाँच → पांच), so each
# word has one spelling in the tables.
_MARKS = str.maketrans({"़": None, "઼": None, "ँ": "ं", "ઁ": "ં"})


def _in(ch: str, block: tuple[int, int]) -> bool:
    return block[0] <= ord(ch) <= block[1]


def _word_script(word: str) -> str | None:
    gu = sum(1 for c in word if _in(c, GUJARATI))
    deva = sum(1 for c in word if _in(c, DEVANAGARI))
    latn = sum(1 for c in word if c.isascii() and c.isalpha())
    if not (gu or deva or latn):
        return None  # a number, a mark: not a content word
    return max((("gu", gu), ("deva", deva), ("latn", latn)), key=lambda kv: kv[1])[0]


def detect_script(text: str) -> str:
    """Return `gu`, `deva` or `latn` — the script of most content words (B4.2).

    A mixed transcript like "રમેશભાઈ nu ketlu baaki છે?" has 2 Gujarati words and 3 Latin ones: Latin.
    Digits do not count. A tie goes to the script with more letters.
    """
    words = Counter(s for w in text.split() if (s := _word_script(w)))
    if not words:
        return "latn"
    best = max(words.values())
    tied = [s for s in ("gu", "deva", "latn") if words.get(s) == best]
    if len(tied) == 1:
        return tied[0]
    letters = {
        "gu": sum(1 for c in text if _in(c, GUJARATI)),
        "deva": sum(1 for c in text if _in(c, DEVANAGARI)),
        "latn": sum(1 for c in text if c.isascii() and c.isalpha()),
    }
    return max(tied, key=lambda s: letters[s])


# --- romanization variants -----------------------------------------------------------------------

# Spelling variant → canonical spelling. Applied to Latin tokens and to romanized script tokens.
VARIANTS: dict[str, str] = {
    "che": "chhe", "6e": "chhe", "chhe": "chhe", "chee": "chhe",
    "apya": "aapya", "aapyaa": "aapya", "apyaa": "aapya",
    "udhar": "udhaar", "udhari": "udhaar", "udhaari": "udhaar", "udhaaar": "udhaar",
    "bhaai": "bhai", "bhay": "bhai", "bhaee": "bhai",
    "behen": "ben", "bahen": "ben", "bhabhee": "bhabhi", "kakaa": "kaka",
    "baki": "baaki", "baakee": "baaki",
    "jamaa": "jama", "aavyaa": "aavya", "avya": "aavya", "malyaa": "malya",
    "rupiyaa": "rupiya", "rupya": "rupiya", "rupees": "rupiya", "rs": "rupiya",
    "chokhaa": "chokha", "laakh": "lakh", "hajaar": "hazaar", "hajar": "hazaar", "hazar": "hazaar",
    "saade": "saadi", "sadi": "saadi", "saadhe": "saadi", "sade": "saadi",
}

# --- honorifics ----------------------------------------------------------------------------------

HONORIFICS_LATN = ("bhabhi", "bhai", "ben", "kaka")  # longest first where prefixes overlap
HONORIFICS_GU = ("ભાભી", "ભાઈ", "બહેન", "બેન", "કાકા")
HONORIFICS_DEVA = ("भाभी", "भाई", "बहन", "बेन", "काका")
HONORIFICS = frozenset(HONORIFICS_LATN + HONORIFICS_GU + HONORIFICS_DEVA)

# Case endings that may be glued after an honorific: રમેશભાઈએ, rameshbhaine, rameshbhainu.
_CASE_LATN = ("", "e", "ne", "nu", "no", "ni", "na")
_CASE_GU = ("", "એ", "ને", "નું", "નો", "ની", "ના")
_CASE_DEVA = ("", "ने", "को", "का", "की", "के")


def _split_honorific(token: str) -> list[str]:
    """`રમેશભાઈએ` → [`રમેશ`, `ભાઈ`, `એ`]; `rameshbhai` → [`ramesh`, `bhai`]; else [token]."""
    for hons, cases in (
        (HONORIFICS_GU, _CASE_GU),
        (HONORIFICS_DEVA, _CASE_DEVA),
        (HONORIFICS_LATN, _CASE_LATN),
    ):
        for hon in hons:
            for case in sorted(cases, key=len, reverse=True):
                tail = hon + case
                if token.endswith(tail) and len(token) - len(tail) >= 2:
                    name = token[: -len(tail)]
                    return [name, hon] + ([case] if case else [])
                if token == tail and case:
                    # "ભાઈએ" on its own: split the case ending off the honorific.
                    return [hon, case]
    return [token]


# --- romanization of Gujarati / Devanagari -------------------------------------------------------

# Keyed on Devanagari code points. Gujarati is the same layout shifted by 0x180.
_CONS = {
    "क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "n",
    "च": "ch", "छ": "chh", "ज": "j", "झ": "jh", "ञ": "n",
    "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n",
    "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
    "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m",
    "य": "y", "र": "r", "ल": "l", "ळ": "l", "व": "v",
    "श": "sh", "ष": "sh", "स": "s", "ह": "h",
}
_VOWELS = {
    "अ": "a", "आ": "aa", "इ": "i", "ई": "i", "उ": "u", "ऊ": "u", "ऋ": "ru",
    "ए": "e", "ऐ": "ai", "ओ": "o", "औ": "au", "ऍ": "e", "ऑ": "o",
}
_MATRAS = {
    "ा": "aa", "ि": "i", "ी": "i", "ु": "u", "ू": "u", "ृ": "ru",
    "े": "e", "ै": "ai", "ो": "o", "ौ": "au", "ॅ": "e", "ॉ": "o",
}
_VIRAMA = "्"
_ANUSVARA = "ं"
_VISARGA = "ः"


def _to_deva(ch: str) -> str:
    return chr(ord(ch) - 0x180) if _in(ch, GUJARATI) else ch


def romanize(token: str) -> str:
    """Romanize one Gujarati or Devanagari token, then apply the variant table.

    Simple and predictable, not a full transliterator: inherent `a` after every consonant except at
    the end of the word. Good enough for `રમેશ` → `ramesh`, `આપ્યા` → `aapya`, `તેલ` → `tel`.
    """
    if not any(_in(c, GUJARATI) or _in(c, DEVANAGARI) for c in token):
        return VARIANTS.get(token, token)
    chars = [_to_deva(c) for c in token]
    out: list[str] = []
    for i, ch in enumerate(chars):
        nxt = chars[i + 1] if i + 1 < len(chars) else ""
        if ch in _CONS:
            out.append(_CONS[ch])
            if nxt in _MATRAS or nxt == _VIRAMA:
                continue
            if nxt == "" or nxt in (_ANUSVARA, _VISARGA):
                continue  # word-final schwa is not spoken
            out.append("a")
        elif ch in _MATRAS:
            out.append(_MATRAS[ch])
        elif ch in _VOWELS:
            out.append(_VOWELS[ch])
        elif ch == _ANUSVARA:
            out.append("n")
        elif ch in (_VIRAMA, _VISARGA):
            continue
        else:
            out.append(ch)
    word = "".join(out)
    return VARIANTS.get(word, word)


# --- language ------------------------------------------------------------------------------------

_GU_WORDS = frozenset(
    "chhe nu ne no ni na aapya aapyu lidhu lidha ketlu ketla baaki jama ma maa karavya aavya "
    "malya vechyu vechya hisaab bataavo aaj aaje ane rupiya bachyu thayu kidhu sahi hata chhelli farithi "
    "rehva aapu aapun devu joie joiye".split()
)
_HI_WORDS = frozenset(
    "hai hain ka ko ki ke diya diye diyaa kitna kitni mein se aaya aaye becha bataao bata kar "
    "karo kiya kiye rupaye aur raha bacha".split()
)
_EN_WORDS = frozenset(
    "the gave give paid pay sold sell how much is of to on in left received today total stock "
    "balance what".split()
)


_GU_ONLY = frozenset(
    "chhe nu aapya aapyu aapi lidhu lidha ketlu ketla karavya karaavyaa ane malya vechyu vechya bachyu "
    "thayu kidhu hata chhelli farithi rehva aavya aavyo".split()
)
_HI_ONLY = frozenset(
    "hai hain diya diye kie kiye kiya rupaye aur kitna kitni mein becha ko ka ki "
    # the same words as `romanize` spells them from Devanagari or Gujarati script (दिया → diyaa)
    "diyaa die kiyaa kitanaa kitani men bechaa kaa".split()
)


def detect_language(script: str, roman_tokens: list[str]) -> str:
    """Return `gu-Gujr`, `gu-Latn`, `hi` or `en` (work-orders §5.2)."""
    if script in ("gu", "deva"):
        # The script alone does not decide the language. Speech-to-text writes in the script of the
        # language it listens in: Gujarati speech can come back in Devanagari ("रमेशभाई ए 450 आप्या",
        # B3.5), and Hindi speech heard by a Gujarati recognizer in Gujarati script ("મોહન કો … દિયા").
        # Only words that one language alone uses decide it ("ne" and "jama" are in both). A tie keeps
        # the language of the script.
        gu_only = sum(t in _GU_ONLY for t in roman_tokens)
        hi_only = sum(t in _HI_ONLY for t in roman_tokens)
        if script == "gu":
            return "hi" if hi_only > gu_only else "gu-Gujr"
        return "gu-Gujr" if gu_only > hi_only else "hi"
    gu = sum(t in _GU_WORDS for t in roman_tokens)
    hi = sum(t in _HI_WORDS for t in roman_tokens)
    en = sum(t in _EN_WORDS for t in roman_tokens)
    if en > gu and en > hi:
        return "en"
    if hi > gu:
        return "hi"
    # Gujarati is the shop's default; a sentence with no markers ("Ramesh 450") reads as gu-Latn.
    return "gu-Latn"


# --- normalize -----------------------------------------------------------------------------------


@dataclass
class Normalized:
    raw: str
    tokens: list[str]
    roman: list[str]
    script: str  # gu | deva | latn
    language: str  # gu-Gujr | gu-Latn | hi | en
    # (index of the name token, honorific as spoken) — kept so the reply can say "Ramesh bhai".
    honorifics: list[tuple[int, str]] = field(default_factory=list)
    # Token indexes that start a new clause after a comma, a danda or a full stop ("…aapya, 2 peti tel").
    breaks: list[int] = field(default_factory=list)

    @property
    def text(self) -> str:
        return " ".join(self.tokens)


def _clean(text: str) -> str:
    text = unicodedata.normalize("NFC", text).translate(_MARKS).translate(_DIGITS).lower()
    text = re.sub(r"(?<=\d),(?=\d)", "", text)  # 1,850 → 1850
    text = re.sub(r"\b(rs|inr)\.?(?=\d)", r"\1 ", text)  # rs450 → rs 450 (₹, /- and - become spaces below)
    # a clause mark (comma, danda, ; ? ! and a "." outside a number) becomes a break token
    text = re.sub(r"(?<!\d)\.|\.(?!\d)", f" {_BREAK} ", text)
    text = re.sub(r"[,;?!।॥|]", f" {_BREAK} ", text)
    # keep letters, combining marks (matras, virama), digits, "." and the break; everything else is a space
    text = "".join(c if unicodedata.category(c)[0] in "LMN" or c in "." + _BREAK else " " for c in text)
    return text


_BREAK = "‖"  # ‖ — never in speech; marks a clause break between tokens

# Multiplier words that speech-to-text glues to the number before them: ચારસો, chaarso, पांचसौ.
_GLUED = ("hazaar", "hajaar", "hajar", "hazar", "lakh", "sau", "so", "હજાર", "લાખ", "સો", "हजार", "लाख", "सौ")


def _split_glued_number(token: str) -> list[str]:
    """`ચારસો` → [`ચાર`, `સો`]; `behazaar` → [`be`, `hazaar`]. Only when the front is a number word."""
    from . import numbers  # late import: numbers imports this module

    if numbers.is_number_word(token):
        return [token]
    for tail in _GLUED:
        if token.endswith(tail) and len(token) > len(tail):
            head = token[: -len(tail)]
            if numbers.is_number_word(head):
                return [head, tail]
    return [token]


def normalize(text: str) -> Normalized:
    cleaned = _clean(text or "")
    tokens: list[str] = []
    honorifics: list[tuple[int, str]] = []
    breaks: list[int] = []
    for raw_tok in cleaned.split():
        if raw_tok == _BREAK:
            if tokens and (not breaks or breaks[-1] != len(tokens)):
                breaks.append(len(tokens))
            continue
        tok = VARIANTS.get(raw_tok, raw_tok)
        parts = [p for part in _split_honorific(tok) for p in _split_glued_number(part)]
        for j, part in enumerate(parts):
            part = VARIANTS.get(part, part)
            if part in HONORIFICS and tokens and j > 0:
                honorifics.append((len(tokens) - 1, part))
            elif part in HONORIFICS and tokens and j == 0 and tokens[-1] not in HONORIFICS:
                honorifics.append((len(tokens) - 1, part))  # "ramesh bhai" written apart
            tokens.append(part)
    roman = [romanize(t) for t in tokens]
    script = detect_script(text or "")
    return Normalized(
        raw=text,
        tokens=tokens,
        roman=roman,
        script=script,
        language=detect_language(script, roman),
        honorifics=honorifics,
        breaks=[b for b in breaks if b < len(tokens)],
    )


def strip_honorifics(text: str) -> str:
    """Romanized name without honorifics: `"Ramesh Bhai"` → `"ramesh"`, `"રમેશભાઈ"` → `"ramesh"`."""
    n = normalize(text)
    return " ".join(r for t, r in zip(n.tokens, n.roman) if t not in HONORIFICS and r not in HONORIFICS)
