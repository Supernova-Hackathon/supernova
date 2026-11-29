"""Customer routes. Thin: validate, call one repo function, return a model."""

from fastapi import APIRouter

from app.contracts.errors import NotFoundError
from app.contracts.models import Customer, Entry
from app.ledger import repo

router = APIRouter(tags=["customers"])


@router.get("/customers", response_model=list[Customer])
def list_customers() -> list[Customer]:
    return sorted(repo.list_customers(), key=lambda c: (-c.balance_paise, c.name))


@router.get("/customers/{customer_id}/entries", response_model=list[Entry])
def customer_entries(customer_id: str) -> list[Entry]:
    if repo.get_customer(customer_id) is None:
        raise NotFoundError(f"Customer {customer_id} not found")
    return repo.list_customer_entries(customer_id)
