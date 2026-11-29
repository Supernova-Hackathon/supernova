"""Exact-match accuracy of the parsers on the test sentences (task B3.6).

    cd backend
    python scripts/accuracy.py                         # rules, and OpenAI when a key is set
    python scripts/accuracy.py --model gpt-4.1-mini --model gpt-4.1   # compare OpenAI models
    python scripts/accuracy.py --rules-only --fail-under 85

Runs each sentence of `app/fixtures/utterances.json` and `app/fixtures/transcripts.json` through each
parser and compares the result with the expected ExtractionResult (`app.understand.compare`: intent,
customer, amount, mode, items, missing). Prints the exact-match percentage per parser and per language
form, then each failure. Targets: rules >= 85%, OpenAI >= 95% (PLAN.md section 12, scenario 9).

OpenAI is called directly, not through the router, so a failed call counts as a miss instead of
falling back to the rules. The key is read from the environment or the repo `.env` and never printed.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from app.config import get_settings  # noqa: E402
from app.providers.base import ProviderError  # noqa: E402
from app.understand import compare, openai_parser, rules_parser  # noqa: E402

FIXTURES = BACKEND / "app" / "fixtures"
TARGET = {"rules": 85, "openai": 95}


@dataclass
class Case:
    id: str
    form: str
    text: str
    expected: dict


@dataclass
class Score:
    parser: str
    hits: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    totals: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    failures: list[tuple[Case, dict]] = field(default_factory=list)

    def add(self, case: Case, ok: bool, detail: dict) -> None:
        self.totals[case.form] += 1
        if ok:
            self.hits[case.form] += 1
        else:
            self.failures.append((case, detail))

    def pct(self, form: str | None = None) -> int:
        hits = sum(self.hits.values()) if form is None else self.hits[form]
        total = sum(self.totals.values()) if form is None else self.totals[form]
        return (hits * 100 + total // 2) // total if total else 0  # whole percent, half up


def load_cases(which: str = "all") -> list[Case]:
    cases: list[Case] = []
    if which in {"all", "utterances"}:
        for r in json.loads((FIXTURES / "utterances.json").read_text(encoding="utf-8"))["utterances"]:
            cases.append(Case(r["id"], r["group"], r["text"], r["expected"]))
    if which in {"all", "transcripts"}:
        for r in json.loads((FIXTURES / "transcripts.json").read_text(encoding="utf-8"))["transcripts"]:
            cases.append(Case(r["id"], f"stt {r['expected']['language']}", r["text"], r["expected"]))
    return cases


def shop() -> tuple[list[dict], list[dict]]:
    seed = json.loads((FIXTURES / "seed.json").read_text(encoding="utf-8"))
    return seed["customers"], seed["products"]


def run(name: str, parse: Callable[[str], object], cases: list[Case]) -> Score:
    score = Score(name)
    for case in cases:
        try:
            got = parse(case.text)
        except ProviderError as exc:
            score.add(case, False, {"error": (exc.reason, exc.detail)})
            continue
        detail = compare.diff(got, case.expected)
        score.add(case, not detail, detail)
    return score


def report(scores: list[Score], out=sys.stdout) -> None:
    forms = sorted({f for s in scores for f in s.totals})
    width = max([len("form")] + [len(f) for f in forms])
    head = "form".ljust(width) + "".join(f"  {s.parser:>18}" for s in scores)
    print(head, file=out)
    print("-" * len(head), file=out)
    for form in forms:
        cells = "".join(f"  {f'{s.pct(form)}% ({s.hits[form]}/{s.totals[form]})':>18}" for s in scores)
        print(form.ljust(width) + cells, file=out)
    print("-" * len(head), file=out)
    total = "".join(f"  {f'{s.pct()}% ({sum(s.hits.values())}/{sum(s.totals.values())})':>18}" for s in scores)
    print("all".ljust(width) + total, file=out)
    for s in scores:
        target = TARGET["openai" if s.parser.startswith("openai") else "rules"]
        verdict = "meets" if s.pct() >= target else "BELOW"
        print(f"\n{s.parser}: {s.pct()}% — {verdict} the {target}% target", file=out)
        for case, detail in s.failures:
            print(f"  FAIL {case.id} [{case.form}] {case.text}", file=out)
            for f, value in detail.items():
                print(f"       {f}: {value}", file=out)


def main(argv: list[str] | None = None, out=sys.stdout) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--model", action="append", default=[], help="OpenAI model to compare (repeat for more)")
    ap.add_argument("--rules-only", action="store_true", help="skip OpenAI even when a key is set")
    ap.add_argument("--set", choices=["all", "utterances", "transcripts"], default="all")
    ap.add_argument("--fail-under", type=int, default=None, help="exit 1 if the rules score is below this")
    args = ap.parse_args(argv)

    cases = load_cases(args.set)
    customers, products = shop()
    scores = [run("rules", lambda t: rules_parser.parse(t, customers, products), cases)]

    if not args.rules_only:
        if get_settings().openai_key_set:
            for model in args.model or [None]:
                label = f"openai {model}" if model else f"openai {get_settings().openai_llm_model}"
                scores.append(run(label, lambda t, m=model: openai_parser.parse(t, customers, products, model=m), cases))
        else:
            print("OPENAI_API_KEY not set: rules only.", file=out)

    report(scores, out)
    if args.fail_under is not None and scores[0].pct() < args.fail_under:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
