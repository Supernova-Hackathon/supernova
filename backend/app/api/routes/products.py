"""Product routes. `low` is true when the stock is at or below `low_stock_at`."""

import re
import secrets

from fastapi import APIRouter, HTTPException

from app.api.routes.transactions import CommitResult, _result
from app.contracts.errors import ConflictError, NotFoundError, ProductExistsError
from app.contracts.models import Product, ProductCreate, ProductUpdate, StockSet
from app.ledger import commit as ledger
from app.ledger import repo
from app.understand.lexicon import UNITS
from app.understand.normalize import romanize

router = APIRouter(tags=["products"])

# The base unit and the size of each unit word, for a product the shop adds by hand. Weight and volume
# units get their real size, so "2 kilo" of a product sold by the kg is read right. Any other unit
# (packet, peti, dabba…) is counted in whole pieces: 1 packet = 1 piece. The voice flow asks for a
# pack size when another unit is spoken.
_SIZES: dict[str, tuple[str, dict[str, int]]] = {
    "kg": ("g", {"kg": 1000, "gram": 1}),
    "gram": ("g", {"gram": 1, "kg": 1000}),
    "litre": ("ml", {"litre": 1000}),
}


def _unit_word(unit: str) -> str:
    """The canonical unit word: "Kilo" → "kg", "packets" → "packet". Unknown words stay, lowercased."""
    u = " ".join(unit.split()).lower()
    for canonical, words in UNITS.items():
        if u == canonical or u in words:
            return canonical
    return u


def _product_id(name: str) -> str:
    """`p_` and the romanized name ("Ghee" → p_ghee, "ઘી" → p_ghi), else a random id."""
    slug = "_".join(romanize(w) for w in name.lower().split())
    slug = re.sub(r"[^a-z0-9]+", "_", slug).strip("_")[:40] or f"item_{secrets.token_hex(3)}"
    existing = {p.id for p in repo.list_products()}
    pid, k = f"p_{slug}", 2
    while pid in existing:
        pid, k = f"p_{slug}_{k}", k + 1
    return pid


@router.get("/products", response_model=list[Product])
def list_products() -> list[Product]:
    return sorted(repo.list_products(), key=lambda p: p.name)


@router.post("/products", response_model=Product, status_code=201)
def create_product(body: ProductCreate) -> Product:
    """Add a product with its price and opening stock.

    The opening stock is written as a "Stock set" entry, like a count set by hand, so the day's record
    shows it. 409 product_exists (same name as a product or one of its spoken names), 400 bad_request.
    """
    name = " ".join(body.name.split())
    if not name:
        raise HTTPException(status_code=400, detail="name must not be empty")
    key = name.casefold()
    for p in repo.list_products():
        if key == p.name.casefold() or key in (a.casefold() for a in p.aliases):
            raise ProductExistsError(f"{p.name} pehla thi chhe.")
    unit = _unit_word(body.unit)
    base_unit, pack_units = _SIZES.get(unit, ("piece", {unit: 1}))
    aliases = list(dict.fromkeys([name.lower()]))
    try:
        product = repo.create_product(_product_id(name), name, unit, base_unit, pack_units, body.price_paise, aliases)
    except ConflictError:
        # Two adds of the same name at once: the second one picked the same id.
        raise ProductExistsError(f"{name} pehla thi chhe.") from None
    if body.qty:
        ledger.set_stock(product.id, body.qty, unit)
        product = repo.get_product(product.id) or product
    return product


@router.patch("/products/{product_id}", response_model=Product)
def update_product(product_id: str, body: ProductUpdate) -> Product:
    """Change the price of one sale unit. The stock count does not change (it has its own route).

    404 not_found, 409 conflict (changed meanwhile), 422 validation_error (negative or not whole paise).
    """
    if repo.get_product(product_id) is None:
        raise NotFoundError(f"Product {product_id} not found")
    try:
        return repo.update_product_price(product_id, body.price_paise)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None


@router.put("/products/{product_id}/stock", response_model=CommitResult)
def set_stock(product_id: str, body: StockSet) -> CommitResult:
    """Set the stock count by hand. Writes a `stock_adjust` entry with the difference.

    The price does not change. 404 not_found, 409 missing_fields (unknown unit), 400 no_change
    (already that count), 409 conflict.
    """
    try:
        entry = ledger.set_stock(product_id, body.qty, body.unit)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None
    return _result(entry)
