"""The day summary route (A4.1). Person C shows it on the Aaj and Report pages."""

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict

from app.contracts.models import Entry
from app.ledger import totals

router = APIRouter(tags=["reports"])


class SummaryResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    summary: totals.DaySummary
    entries: list[Entry]


@router.get("/summary/today", response_model=SummaryResponse)
def summary_today() -> SummaryResponse:
    day = totals.today()
    return SummaryResponse(summary=totals.get_day_summary(day), entries=totals.get_day_entries(day))
