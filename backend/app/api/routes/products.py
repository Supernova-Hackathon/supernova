"""Product routes. `low` is true when the stock is at or below `low_stock_at`."""

from fastapi import APIRouter

from app.contracts.models import Product
from app.ledger import repo

router = APIRouter(tags=["products"])


@router.get("/products", response_model=list[Product])
def list_products() -> list[Product]:
    return sorted(repo.list_products(), key=lambda p: p.name)
