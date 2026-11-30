"""Product routes. `low` is true when the stock is at or below `low_stock_at`."""

from fastapi import APIRouter, HTTPException

from app.api.routes.transactions import CommitResult, _result
from app.contracts.models import Product, StockSet
from app.ledger import commit as ledger
from app.ledger import repo

router = APIRouter(tags=["products"])


@router.get("/products", response_model=list[Product])
def list_products() -> list[Product]:
    return sorted(repo.list_products(), key=lambda p: p.name)


@router.put("/products/{product_id}/stock", response_model=CommitResult)
def set_stock(product_id: str, body: StockSet) -> CommitResult:
    """Set the stock count by hand. Writes a `stock_adjust` entry with the difference.

    404 not_found, 409 missing_fields (unknown unit), 400 no_change (already that count), 409 conflict.
    """
    try:
        entry = ledger.set_stock(product_id, body.qty, body.unit)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None
    return _result(entry)
