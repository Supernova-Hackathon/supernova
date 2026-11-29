"""A5.2: no float in the ledger.

Money is integer paise and quantity is an integer (work-orders section 5.2). The scan reads each file in
`backend/app/ledger/` as Python tokens, so a comment or a string that says "float" is not a hit.
"""

import io
import tokenize
from decimal import Decimal
from pathlib import Path

import pytest

from app.contracts.models import Customer, Entry, Product
from app.ledger import commit, repo

LEDGER = Path(__file__).resolve().parents[1] / "ledger"


def _is_float_literal(token: str) -> bool:
    t = token.lower().replace("_", "")
    if t.startswith(("0x", "0o", "0b")):
        return False
    return "." in t or "e" in t or t.endswith("j")


def scan_source(source: str) -> list[str]:
    """Each `float(` call and each decimal, exponent or complex number literal, as `line: text`."""
    hits: list[str] = []
    tokens = [t for t in tokenize.generate_tokens(io.StringIO(source).readline) if t.type != tokenize.NL]
    for i, tok in enumerate(tokens):
        if tok.type == tokenize.NAME and tok.string == "float":
            nxt = tokens[i + 1] if i + 1 < len(tokens) else None
            if nxt is not None and nxt.type == tokenize.OP and nxt.string == "(":
                hits.append(f"{tok.start[0]}: float(")
        elif tok.type == tokenize.NUMBER and _is_float_literal(tok.string):
            hits.append(f"{tok.start[0]}: {tok.string}")
    return hits


def scan(path: Path) -> list[str]:
    return [f"{path.name}:{hit}" for hit in scan_source(path.read_text(encoding="utf-8"))]


def ledger_files() -> list[Path]:
    return sorted(LEDGER.rglob("*.py"))


def test_ledger_folder_is_found():
    names = {p.name for p in ledger_files()}
    assert {"commit.py", "repo.py", "totals.py"} <= names


@pytest.mark.parametrize("path", ledger_files(), ids=lambda p: p.name)
def test_ledger_has_no_float(path):
    assert scan(path) == []


@pytest.mark.parametrize(
    "source",
    ["x = float(y)\n", "x = float (y)\n", "rate = 1.5\n", "rate = .5\n", "big = 1e3\n", "z = 2j\n", "r = 10_000.0\n"],
)
def test_scan_catches_a_float(tmp_path, source):
    bad = tmp_path / "bad.py"
    bad.write_text(source, encoding="utf-8")
    assert scan(bad), source


@pytest.mark.parametrize(
    "source",
    [
        "# float(x) in a comment\n",
        "msg = 'float( 1.5'\n",
        "x = 45000\n",
        "mask = 0xFF\n",
        "ttl = 15 * 60\n",
        "is_float = True\n",
        "def f(x: float): ...\n",
    ],
)
def test_scan_ignores_what_is_not_a_float(source):
    assert scan_source(source) == []


# ---------------------------------------------------------------------------
# boto3 reads numbers as Decimal; the ledger changes them to int
# ---------------------------------------------------------------------------


def _raw(sk: str) -> dict:
    return repo.table().get_item(Key={"PK": repo.pk(), "SK": sk})["Item"]


def test_customer_and_product_numbers_come_back_as_int(seeded):
    raw_c = _raw(repo.cust_sk("c_ramesh"))
    raw_p = _raw(repo.prod_sk("p_oil"))
    assert isinstance(raw_c["balancePaise"], Decimal) and isinstance(raw_p["stockBase"], Decimal)

    c: Customer = repo.item_to_customer(raw_c)
    p: Product = repo.item_to_product(raw_p)
    for value in (c.balance_paise, c.version, p.price_paise, p.stock_base, p.low_stock_at, *p.pack_units.values()):
        assert type(value) is int


def test_entry_numbers_come_back_as_int(seeded, hero_draft):
    repo.put_draft(hero_draft)
    commit.commit(hero_draft, "haan", "voice")
    raw = repo.get_last_entry_item()
    assert isinstance(raw["cashPaise"], Decimal)

    e: Entry = repo.item_to_entry(raw)
    assert type(e.cash_paise) is int and type(e.credit_paise) is int
    for item in e.items:
        for name, value in item.model_dump().items():
            assert not isinstance(value, (float, Decimal)), name


def test_a_fractional_number_from_dynamodb_is_refused():
    assert repo._int(Decimal("45000")) == 45000
    with pytest.raises(ValueError):
        repo._int(Decimal("1.5"))
