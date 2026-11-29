"""The commit route. Person A returns only a reason code on a refusal. Person B speaks the reason."""

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict

from app.contracts.errors import NotFoundError
from app.contracts.models import CommitRequest, Customer, Entry, Product
from app.ledger import commit as ledger_commit
from app.ledger import repo

router = APIRouter(tags=["transactions"])


class CommitResult(BaseModel):
    """The stored entry and the values read back after the write (PLAN.md section 7)."""

    model_config = ConfigDict(extra="forbid")

    entry: Entry
    customer: Customer | None = None
    products: list[Product] = []


@router.post("/commit", response_model=CommitResult)
def commit(body: CommitRequest) -> CommitResult:
    draft = repo.get_draft(body.draft_id)
    if draft is None:
        raise NotFoundError(f"Draft {body.draft_id} not found or expired")
    entry = ledger_commit.commit(draft, body.confirm_text, body.source)
    customer = repo.get_customer(entry.customer_id) if entry.customer_id else None
    product_ids = sorted({i.product_id for i in entry.items})
    products = [p for p in (repo.get_product(pid) for pid in product_ids) if p is not None]
    return CommitResult(entry=entry, customer=customer, products=products)
