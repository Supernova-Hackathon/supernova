"""Customer routes. Thin: validate, call one repo function, return a model."""

from fastapi import APIRouter, HTTPException

from app.contracts.errors import NotFoundError
from app.contracts.models import Customer, CustomerUpdate, Entry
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


@router.get("/customers/{customer_id}", response_model=Customer)
def get_customer(customer_id: str) -> Customer:
    customer = repo.get_customer(customer_id)
    if customer is None:
        raise NotFoundError(f"Customer {customer_id} not found")
    return customer


@router.patch("/customers/{customer_id}", response_model=Customer)
def update_customer(customer_id: str, body: CustomerUpdate) -> Customer:
    """Change the name and/or the phone. A field left out stays; `phone: null` or "" clears it.

    A rename keeps the old name in `aliases`, so the customer is still found by it.
    404 not_found, 409 conflict (changed meanwhile), 400 bad_request (blank name).
    """
    kwargs: dict = {}
    if "name" in body.model_fields_set and body.name is not None:
        kwargs["name"] = body.name
    if "phone" in body.model_fields_set:
        kwargs["phone"] = body.phone
    try:
        return repo.update_customer(customer_id, **kwargs)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None
