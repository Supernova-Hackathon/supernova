from app.understand.match import match_customer, match_product

SEED = [
    {"id": "c_ramesh", "name": "Ramesh Bhai"},
    {"id": "c_mohan", "name": "Mohan Bhai"},
    {"id": "c_suresh", "name": "Suresh Patel"},
    {"id": "c_amit", "name": "Amit Shah"},
]

TWO_RAMESH = [
    {"id": "c_ramesh_patel", "name": "Ramesh Patel"},
    {"id": "c_ramesh_shah", "name": "Ramesh Shah"},
    {"id": "c_mohan", "name": "Mohan Bhai"},
]


def test_done_test_two_ramesh_is_ambiguous():
    r = match_customer("Ramesh", TWO_RAMESH)
    assert r.status == "ambiguous"
    assert {c.id for c in r.candidates} == {"c_ramesh_patel", "c_ramesh_shah"}
    assert r.id is None  # never pick one


def test_full_name_breaks_the_tie():
    r = match_customer("Ramesh Patel", TWO_RAMESH)
    assert r.status == "match" and r.id == "c_ramesh_patel"


def test_honorific_is_ignored():
    assert match_customer("Mohan bhai", SEED).id == "c_mohan"
    assert match_customer("Ramesh", SEED).id == "c_ramesh"


def test_gujarati_script_name():
    assert match_customer("રમેશભાઈ", SEED).id == "c_ramesh"


def test_spelling_slip_still_matches():
    assert match_customer("Sures", SEED).id == "c_suresh"


def test_unknown_customer():
    r = match_customer("Kiran bhai", SEED)
    assert r.status == "unknown" and r.candidates == []


def test_alias():
    customers = [{"id": "c_amit", "name": "Amit Shah", "aliases": ["Amitbhai Shah", "Shahji"]}]
    assert match_customer("Shahji", customers).id == "c_amit"


def test_objects_work_too():
    class C:
        def __init__(self, id, name):
            self.id, self.name, self.aliases = id, name, []

    assert match_customer("Amit", [C("c_amit", "Amit Shah")]).id == "c_amit"


def test_product_exact_and_fuzzy():
    assert match_product("તેલ").id == "p_oil"
    assert match_product("biskitt").id == "p_biscuit"
    assert match_product("ghee").status in ("unknown", "low")


def test_first_name_alias_does_not_decide_between_two_customers():
    customers = [
        {"id": "c_ramesh", "name": "Ramesh Bhai", "aliases": ["ramesh", "ramesh bhai"]},
        {"id": "c_ramesh_shah", "name": "Ramesh Shah"},
    ]
    r = match_customer("Ramesh", customers)
    assert r.status == "ambiguous" and {c.id for c in r.candidates} == {"c_ramesh", "c_ramesh_shah"}
    assert match_customer("Ramesh Shah", customers).id == "c_ramesh_shah"
