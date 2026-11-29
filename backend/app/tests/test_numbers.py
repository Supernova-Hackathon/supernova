"""Number parser tests (task B1.3)."""

import pytest

from app.understand.numbers import parse, parse_text, parse_value

# (sentence, rupees) — gu script, gu-Latn, hi script, hi-Latn, en
VALUES = [
    # done test
    ("saadi chaar so", 450),
    ("dodh hazaar", 1500),
    ("ढाई सौ", 250),
    # digits
    ("1850", 1850),
    ("1,850", 1850),
    ("૪૫૦", 450),
    ("४५०", 450),
    ("2 hazaar", 2000),
    # money marks
    ("₹450", 450),
    ("₹1,850", 1850),
    ("Rs 450", 450),
    ("Rs.450", 450),
    ("rs450", 450),
    ("450/-", 450),
    # Gujarati script
    ("દોઢ સો", 150),
    ("સાડા ચાર સો", 450),
    ("બે હજાર પાંચ સો", 2500),
    ("અઢી હજાર", 2500),
    ("સવા સો", 125),
    ("એક લાખ", 100000),
    ("પચાસ", 50),
    # Gujarati romanized
    ("dhai hazaar", 2500),
    ("chaar so pachaas", 450),
    ("be hazaar", 2000),
    ("paune be so", 175),
    ("ek lakh vees hazaar", 120000),
    ("so rupiya", 100),
    ("pandar so", 1500),
    # Hindi script
    ("डेढ हज़ार", 1500),
    ("साढ़े तीन सौ", 350),
    ("पाँच सौ", 500),
    ("सवा सौ", 125),
    ("पौने दो सौ", 175),
    # Hindi romanized
    ("dedh sau", 150),
    ("teen sau pachaas", 350),
    ("Ramesh bhai ka kitna? sattar", 70),
    # English
    ("four fifty", 450),
    ("two thousand", 2000),
    ("twenty five", 25),
    ("two thousand five hundred", 2500),
    ("one lakh", 100000),
]


@pytest.mark.parametrize("text, value", VALUES)
def test_value(text, value):
    assert parse_value(text) == value


def test_at_least_25_cases():
    assert len(VALUES) >= 25


def test_two_numbers_in_hero_sentence():
    hits = parse_text("Ramesh bhai ne 450 rupiya cash aapya ane 2 peti tel udhaar lidhu")
    assert [h.value for h in hits] == [450, 2]
    assert all(not h.ambiguous for h in hits)


def test_language_decides_sattar():
    assert parse_value("sattar rupiya aapya chhe") == 17  # gu-Latn
    assert parse_value("sattar rupaye diye hai") == 70  # hi


def test_fraction_without_multiplier_stays_in_quarters():
    (hit,) = parse_text("dodh kilo")
    assert hit.value is None and hit.quarters == 6
    (hit,) = parse_text("2.5 kilo")
    assert hit.quarters == 10


def test_results_are_ints():
    for text, _ in VALUES:
        for hit in parse_text(text):
            assert isinstance(hit.quarters, int)
            assert hit.value is None or isinstance(hit.value, int)


# --- two possible readings ------------------------------------------------------------------------

AMBIGUOUS = [
    ("saadhi aath so", 850, 60),  # saadhi heard near saath
    ("saat so", 700, 6000),  # saat / saath
    ("saath so", 6000, 700),
    ("saat rupiya", 7, 60),
    ("tees", 30, 3),
]


@pytest.mark.parametrize("text, value, alt", AMBIGUOUS)
def test_two_readings_flag(text, value, alt):
    (hit,) = parse_text(text)
    assert hit.ambiguous
    assert hit.value == value
    assert hit.alt == alt


def test_sattar_without_language_is_ambiguous():
    (hit,) = parse(["sattar"], lang=None)
    assert hit.ambiguous and hit.value == 17 and hit.alt == 70


# --- no number ------------------------------------------------------------------------------------


@pytest.mark.parametrize("text", ["haan", "Tel ketlu bachyu chhe?", "", "So how much?"])
def test_no_number(text):
    assert parse_text(text) == []
