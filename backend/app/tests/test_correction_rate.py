"""A4.4: the correction-rate counter."""

from datetime import datetime, timedelta, timezone

import pytest

from app.ledger import totals
from app.ledger.commit import commit

IST = timezone(timedelta(hours=5, minutes=30))
DAY = "2026-11-29"
NOW = datetime(2026, 11, 29, 18, 4, 11, tzinfo=IST)


def test_four_commits_with_one_correction_give_75_pct(seeded, hero_draft):
    for n in range(4):
        draft = hero_draft.model_copy(update={"draft_id": f"d_{n}", "corrected": n == 2})
        commit(draft, "haan", "voice", now=NOW + timedelta(minutes=n))
    s = totals.get_day_summary(DAY)
    assert (s.txn_count, s.corrections) == (4, 1)
    assert s.confirmed_without_correction_pct == 75
    assert s.totals_match


@pytest.mark.parametrize(
    ("count", "corrections", "pct"),
    [(0, 0, None), (1, 0, 100), (1, 1, 0), (3, 1, 67), (8, 1, 88), (200, 1, 100), (201, 2, 99)],
)
def test_pct_is_a_whole_number_rounded_half_up(count, corrections, pct):
    assert totals.correction_free_pct(count, corrections) == pct
