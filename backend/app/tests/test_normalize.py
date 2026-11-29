import pytest

from app.understand.normalize import detect_script, normalize, romanize, strip_honorifics


def test_done_test_gujarati_script():
    n = normalize("રમેશભાઈએ ૪૫૦ આપ્યા")
    assert n.script == "gu"
    assert n.language == "gu-Gujr"
    assert n.tokens == ["રમેશ", "ભાઈ", "એ", "450", "આપ્યા"]
    assert n.roman == normalize("ramesh bhai e 450 aapya").tokens
    assert n.honorifics == [(0, "ભાઈ")]


def test_romanized_glued_honorific():
    n = normalize("Rameshbhai e 450 apya")
    assert n.tokens == ["ramesh", "bhai", "e", "450", "aapya"]
    assert n.honorifics == [(0, "bhai")]
    assert n.script == "latn"


def test_separate_honorific_is_recorded():
    n = normalize("Mohan bhai ne 2 peti tel")
    assert n.honorifics == [(0, "bhai")]


def test_devanagari_digits_and_honorific():
    n = normalize("रमेश भाई ने ५०० रुपये दिए")
    assert n.script == "deva"
    assert n.language == "hi"
    assert "500" in n.tokens
    assert n.honorifics == [(0, "भाई")]


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Ramesh ne 1,850 aapya!", ["ramesh", "ne", "1850", "aapya"]),
        ("2.5 kilo, please.", ["2.5", "kilo", "please"]),
        ("Tel ketlu bachyu che?", ["tel", "ketlu", "bachyu", "chhe"]),
        ("baaki 6e", ["baaki", "chhe"]),
        ("udhar aapyaa", ["udhaar", "aapya"]),
        ("udhari", ["udhaar"]),
    ],
)
def test_latin_cleanup_and_variants(text, expected):
    assert normalize(text).tokens == expected


def test_nukta_and_chandrabindu_are_folded():
    assert normalize("हज़ार पाँच").tokens == ["हजार", "पांच"]


@pytest.mark.parametrize(
    "text, lang",
    [
        ("Ramesh bhai nu ketlu baaki chhe?", "gu-Latn"),
        ("Ramesh bhai ka kitna baaki hai?", "hi"),
        ("How much stock of rice is left?", "en"),
        ("Ramesh 450", "gu-Latn"),
    ],
)
def test_language(text, lang):
    assert normalize(text).language == lang


def test_romanize_words():
    assert romanize("તેલ") == "tel"
    assert romanize("ઉધાર") == "udhaar"
    assert romanize("रमेश") == "ramesh"


def test_detect_script_mixed_prefers_majority():
    assert detect_script("રમેશભાઈ ને 2 bori") == "gu"


def test_strip_honorifics():
    assert strip_honorifics("Ramesh Bhai") == "ramesh"
    assert strip_honorifics("રમેશભાઈ") == "ramesh"
    assert strip_honorifics("Amit Shah") == "amit shah"


def test_empty():
    n = normalize("   ")
    assert n.tokens == [] and n.script == "latn"
