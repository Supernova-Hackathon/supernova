"""The day totals (A4.1) and the correction rate (A4.4). Owned by Person A.

The `DAY#<date>` item holds the running totals. `commit` and `undo_last` add to it in the same
transaction as the entry. This module reads it, adds the stock changes of the day and checks the
totals against the sum of the entries.

Person B calls `get_day_summary` and speaks the numbers. Person C shows them on the Aaj page.
No float here: money is integer paise, the percentage is an integer.
"""

from __future__ import annotations

import logging
from datetime import date as Date
from datetime import datetime
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field, StrictInt

from app.config import get_settings
from app.contracts.models import DayTotals, Entry
from app.ledger import repo

log = logging.getLogger("khata.totals")

TOTAL_FIELDS = ("cash_paise", "upi_paise", "credit_given_paise", "credit_collected_paise", "txn_count", "corrections")


class DayStockChange(BaseModel):
    """The net stock change of one product in the day, in base units (g, ml, pieces)."""

    model_config = ConfigDict(extra="forbid")

    product_id: str
    name: str
    base_unit: str
    sold_base: StrictInt = 0
    restocked_base: StrictInt = 0
    adjusted_base: StrictInt = Field(default=0, description="Stock counts set by hand (Sudharo), signed.")
    net_base: StrictInt = Field(default=0, description="restocked + adjusted - sold.")


class DaySummary(BaseModel):
    """The totals of one shop day."""

    model_config = ConfigDict(extra="forbid")

    date: str
    cash_paise: StrictInt = 0
    upi_paise: StrictInt = 0
    received_paise: StrictInt = 0
    credit_given_paise: StrictInt = 0
    credit_collected_paise: StrictInt = 0
    txn_count: StrictInt = 0
    corrections: StrictInt = 0
    confirmed_without_correction_pct: StrictInt | None = Field(
        default=None, description="Entries confirmed with no correction, in whole percent. Null with no entries."
    )
    stock_changes: list[DayStockChange] = Field(default_factory=list)
    totals_match: bool = True


# ---------------------------------------------------------------------------
# Public
# ---------------------------------------------------------------------------


def today() -> str:
    """Today in the shop time zone (`SHOP_TIMEZONE`), as `YYYY-MM-DD`."""
    return datetime.now(ZoneInfo(get_settings().shop_timezone)).date().isoformat()


def get_day_totals(date: str | Date | None = None) -> DayTotals:
    """The `DAY#` item of the day. A day with no entries gives zeros."""
    day = _day(date)
    item = repo.get_day_item(day) or {}
    return DayTotals(
        date=day,
        cash_paise=repo._int(item.get("cashPaise", 0)),
        upi_paise=repo._int(item.get("upiPaise", 0)),
        credit_given_paise=repo._int(item.get("creditGivenPaise", 0)),
        credit_collected_paise=repo._int(item.get("creditCollectedPaise", 0)),
        txn_count=repo._int(item.get("txnCount", 0)),
        corrections=repo._int(item.get("corrections", 0)),
    )


def get_day_entries(date: str | Date | None = None) -> list[Entry]:
    """The entries of the day, newest first. A reversal is an entry too."""
    return [repo.item_to_entry(i) for i in repo.list_day_entry_items(_day(date))]


def get_day_summary(date: str | Date | None = None) -> DaySummary:
    """Cash, UPI, credit given, credit collected, entry count, corrections and stock changes."""
    day = _day(date)
    totals = get_day_totals(day)
    items = repo.list_day_entry_items(day)
    mismatches = _compare(totals, sum_entry_items(day, items))
    if mismatches:
        log.warning("day totals of %s do not match the entries: %s", day, ", ".join(sorted(mismatches)))
    return DaySummary(
        date=day,
        cash_paise=totals.cash_paise,
        upi_paise=totals.upi_paise,
        received_paise=totals.cash_paise + totals.upi_paise,
        credit_given_paise=totals.credit_given_paise,
        credit_collected_paise=totals.credit_collected_paise,
        txn_count=totals.txn_count,
        corrections=totals.corrections,
        confirmed_without_correction_pct=correction_free_pct(totals.txn_count, totals.corrections),
        stock_changes=_stock_changes(items),
        totals_match=not mismatches,
    )


def correction_free_pct(txn_count: int, corrections: int) -> int | None:
    """The share of entries confirmed with no correction, in whole percent (rounded half up)."""
    if txn_count <= 0:
        return None
    clean = max(txn_count - corrections, 0)
    return (clean * 200 + txn_count) // (2 * txn_count)


def check_day(date: str | Date | None = None) -> dict[str, tuple[int, int]]:
    """Compare the `DAY#` item with the sum of the entries of the day.

    Return {field: (day item value, sum of entries)} for each field that differs. Empty means equal.
    """
    day = _day(date)
    return _compare(get_day_totals(day), sum_entry_items(day, repo.list_day_entry_items(day)))


def sum_entry_items(day: str, items: list[dict]) -> DayTotals:
    """The day totals made again from the entry items, the same way `commit` and `undo_last` add them.

    A normal entry counts +1 and a reversal -1 (it cancels one entry). Its amounts are already negative.
    A `stock_adjust` entry has no money and counts +1, like any entry.
    """
    sums = dict.fromkeys(TOTAL_FIELDS, 0)
    for item in items:
        by_mode = repo.item_by_mode(item)
        sums["cash_paise"] += by_mode["cash"]
        sums["upi_paise"] += by_mode["upi"]
        sums["credit_given_paise"] += repo._int(item.get("creditPaise", 0))
        if item.get("customerId"):
            cash_sales = sum(repo._int(i["amountPaise"]) for i in item.get("items", []) if i["kind"] == "cash_sale")
            sums["credit_collected_paise"] += repo._int(item.get("cashPaise", 0)) - cash_sales
        sign = -1 if item.get("type") == "reversal" else 1
        sums["txn_count"] += sign
        if item.get("corrected"):
            sums["corrections"] += sign
    return DayTotals(date=day, **sums)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _day(date: str | Date | None) -> str:
    if date is None:
        return today()
    if isinstance(date, Date):
        return date.isoformat()
    return Date.fromisoformat(date).isoformat()  # refuses a bad date


def _compare(stored: DayTotals, summed: DayTotals) -> dict[str, tuple[int, int]]:
    return {
        f: (getattr(stored, f), getattr(summed, f)) for f in TOTAL_FIELDS if getattr(stored, f) != getattr(summed, f)
    }


def _stock_changes(items: list[dict]) -> list[DayStockChange]:
    """The net stock change per product. A sale lowers the stock, a restock raises it, a stock count
    set by hand (`adjust`, signed) moves it either way.

    The items of a reversal have negative base quantities, so a reversed sale gives the stock back.
    """
    sold: dict[str, int] = {}
    restocked: dict[str, int] = {}
    adjusted: dict[str, int] = {}
    for item in items:
        for line in item.get("items", []):
            pid, qty = line["productId"], repo._int(line["baseQty"])
            target = {"restock": restocked, "adjust": adjusted}.get(line["kind"], sold)
            target[pid] = target.get(pid, 0) + qty
    changes = []
    for pid in sorted(set(sold) | set(restocked) | set(adjusted)):
        s, r, a = sold.get(pid, 0), restocked.get(pid, 0), adjusted.get(pid, 0)
        if s == 0 and r == 0 and a == 0:
            continue
        product = repo.get_product(pid)
        changes.append(
            DayStockChange(
                product_id=pid,
                name=product.name if product else pid,
                base_unit=product.base_unit if product else "",
                sold_base=s,
                restocked_base=r,
                adjusted_base=a,
                net_base=r + a - s,
            )
        )
    return changes
