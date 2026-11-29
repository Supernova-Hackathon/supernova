"""No reply mixes two languages by mistake (task B5.2).

Every template is filled with values in its own form (names, products and units from the same
script) and checked: a script reply has no Latin word but the brand "UPI"; Gujarati script has no
Devanagari and the other way round; a romanized or English reply has no Indic script; an English
reply has no romanized Gujarati or Hindi word.
"""

import re
import string

import pytest

from app.understand import replies

ALLOWED_LATIN = {"UPI"}  # a brand name, said this way in every language
GU_HI_ROMAN = {"jama", "udhaar", "baaki", "chhe", "thai", "karo", "nathi", "bolo", "hai", "nahi", "aaje", "ketla",
               "sahi", "rupiya", "kai", "aapyu", "vechya", "aavya", "peti", "bori", "nang", "khata"}

NAMES = {"gu-Latn": "Ramesh bhai", "gu-Gujr": "રમેશભાઈ", "hi": "रमेश भाई", "en": "Ramesh bhai"}


def _values(template: str, lang: str) -> dict:
    out = {}
    for _, field, _, _ in string.Formatter().parse(template):
        if not field:
            continue
        if field in {"amount", "alt", "balance", "cash", "upi", "given", "collected"}:
            out[field] = "₹1,25,000"
        elif field in {"who", "name", "options"}:
            out[field] = NAMES[lang]
        elif field == "product":
            out[field] = replies.product_word("p_oil", lang)
        elif field == "unit":
            out[field] = replies.UNIT_WORDS["peti"][lang]
        elif field == "base":
            out[field] = replies._BASE["g"][lang]
        elif field in {"qty", "count"}:
            out[field] = "2"
        elif field in {"left", "items"}:
            out[field] = replies.qty_unit(2, "peti", lang)
        elif field == "when":
            out[field] = replies.days_ago(3, lang)
        elif field == "mode":
            out[field] = replies._MODE["cash"][lang]
        else:
            raise AssertionError(f"no sample for {{{field}}}")
    return out


def _problems(text: str, lang: str) -> list[str]:
    found = []
    latin = set(re.findall(r"[A-Za-z]+", text))
    if lang in {"gu-Gujr", "hi"} and latin - ALLOWED_LATIN:
        found.append(f"Latin words {sorted(latin - ALLOWED_LATIN)}")
    if lang == "gu-Gujr" and re.search(r"[ऀ-ॿ]", text):
        found.append("Devanagari in Gujarati script")
    if lang == "hi" and re.search(r"[઀-૿]", text):
        found.append("Gujarati script in Hindi")
    if lang in {"gu-Latn", "en"} and re.search(r"[ऀ-૿]", text):
        found.append("Indic script in a romanized reply")
    if lang == "en":
        words = {w.lower() for w in latin} & GU_HI_ROMAN
        if words:
            found.append(f"Gujarati or Hindi words {sorted(words)}")
    return found


CASES = [(key, lang) for key in replies.T for lang in replies.FORMS]


@pytest.mark.parametrize("key, lang", CASES, ids=[f"{k}-{l}" for k, l in CASES])
def test_done_test_no_template_mixes_languages(key, lang):
    template = replies.T[key][lang]
    text = template.format(**_values(template, lang))
    assert _problems(text, lang) == [], text


@pytest.mark.parametrize("lang", replies.FORMS)
def test_word_tables_are_in_their_own_form(lang):
    words = [f[lang] for f in replies.PRODUCT_WORDS.values()] + [f[lang] for f in replies.UNIT_WORDS.values()]
    words += [f[lang] for f in replies._BASE.values()] + [f[lang] for f in replies._BASE_WORD.values()]
    for word in words:
        assert _problems(word, lang) == [], (lang, word)


def test_the_checker_catches_a_mixed_reply():
    assert _problems("કઈ વસ્તુ અને કેટલી quantity આપી?", "gu-Gujr")
    assert _problems("Ramesh bhai ne udhaar aapyu", "en")
    assert _problems("₹450 UPI ma aavya", "gu-Gujr") == ["Latin words ['aavya', 'ma']"]
