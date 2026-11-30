"""The commit and undo routes. Person A returns only a reason code on a refusal. Person B speaks the reason."""

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict

from app.contracts.errors import NotFoundError
from app.contracts.models import CommitRequest, Customer, Entry, Product, Source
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
    if draft.replaces_id:  # an edit of a saved entry: cancel it and save the corrected copy
        entry = ledger_commit.correct_draft(draft, body.confirm_text, body.source)
    else:
        entry = ledger_commit.commit(draft, body.confirm_text, body.source)
    return _result(entry)


class UndoRequest(BaseModel):
    """Optional. `confirm_text` is what the user said or tapped, for example "chhelli entry cancel karo"."""

    model_config = ConfigDict(extra="forbid")

    confirm_text: str = "undo"
    source: Source = "typed"


@router.post("/undo", response_model=CommitResult)
def undo(body: UndoRequest | None = None) -> CommitResult:
    """Reverse the last entry (within 5 minutes). Returns the reversing entry and the values after it.

    A refusal is HTTP 409 with the code nothing_to_undo, undo_too_old or already_reversed.
    """
    body = body or UndoRequest()
    return _result(ledger_commit.undo_last(body.confirm_text, body.source))


def _result(entry: Entry) -> CommitResult:
    customer = repo.get_customer(entry.customer_id) if entry.customer_id else None
    product_ids = sorted({i.product_id for i in entry.items})
    products = [p for p in (repo.get_product(pid) for pid in product_ids) if p is not None]
    return CommitResult(entry=entry, customer=customer, products=products)
