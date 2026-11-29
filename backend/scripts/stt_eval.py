"""Evaluate the OpenAI transcription models on the team's recordings (task A3.3).

    cd backend
    python scripts/stt_eval.py --list-models          # what the key can use
    python scripts/stt_eval.py --dry-run              # check the recordings, no API calls
    python scripts/stt_eval.py                        # run, write docs/stt-eval.md
    python scripts/stt_eval.py --set-default          # also set the winner in config.py

Recordings live in `reference/audio/` (git-ignored; never commit audio). One `.txt` per recording holds
the correct words. The file name gives the language and the noise:

    <lang>_<nn>[_noise].<ext>     lang = gu | hi | hinglish | gu-en      e.g. gu-en_03_fan.webm

`_noise`, `_fan` or `_tv` in the name marks a noisy recording.

Each recording runs through each model twice: with no `language` value, and with the language chip.
Scores put what decides the ledger first: numbers, customer names, product words, script kept, then the
rule-parser draft match and the time. The key is read from the environment or the repo `.env` and is
never printed.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import statistics
import sys
import time
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
REPO = BACKEND.parent
sys.path.insert(0, str(BACKEND))

from app.understand import lexicon, numbers  # noqa: E402
from app.understand.normalize import detect_script, normalize  # noqa: E402
from app.understand.rules_parser import parse  # noqa: E402

AUDIO_DIR = REPO / "reference" / "audio"
OUT = REPO / "docs" / "stt-eval.md"
CONFIG = BACKEND / "app" / "config.py"
STT_CLIENT = BACKEND / "app" / "providers" / "stt" / "openai.py"
SEED = BACKEND / "app" / "fixtures" / "seed.json"
AUDIO_EXT = {".webm", ".ogg", ".mp4", ".m4a", ".wav", ".mp3"}
NOISE_TAGS = {"noise", "fan", "tv"}
CHIP = {"gu": "gu-IN", "gu-en": "gu-IN", "hi": "hi-IN", "hinglish": "hi-IN", "en": "en-IN"}
SETTINGS = ("no language", "chip language")


# ---------------------------------------------------------------------------
# Setup
# ---------------------------------------------------------------------------


def load_dotenv(path: Path) -> None:
    """Set missing variables from a .env file. Values are never printed."""
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        name, value = name.strip(), value.strip().strip('"').strip("'")
        if value and not os.environ.get(name):
            os.environ[name] = value


@dataclass
class Recording:
    path: Path
    reference: str
    lang: str
    noisy: bool

    @property
    def chip(self) -> str:
        return CHIP.get(self.lang, "gu-IN")


def find_recordings(folder: Path) -> tuple[list[Recording], list[str]]:
    recs, problems = [], []
    for p in sorted(folder.glob("*")):
        if p.suffix.lower() not in AUDIO_EXT:
            continue
        txt = p.with_suffix(".txt")
        if not txt.is_file():
            problems.append(f"{p.name}: no {txt.name}")
            continue
        parts = p.stem.split("_")
        lang = parts[0].lower()
        if lang not in CHIP:
            problems.append(f"{p.name}: language prefix {lang!r} is not one of {sorted(CHIP)}")
        noisy = bool(NOISE_TAGS & {x.lower() for x in parts[1:]})
        recs.append(Recording(p, txt.read_text(encoding="utf-8").strip(), lang, noisy))
    return recs, problems


def vocabulary() -> list[str]:
    seed = json.loads(SEED.read_text(encoding="utf-8"))
    words: list[str] = []
    for c in seed["customers"]:
        words += [c["name"], *c.get("aliases", [])]
    for p in seed["products"]:
        words += [p["name"], *p.get("aliases", [])]
    return words


def transcription_models(client) -> list[str]:
    ids = sorted(m.id for m in client.models.list())
    # Diarize, live and realtime models do not take a plain file on /audio/transcriptions.
    skip = ("diarize", "live", "realtime")
    return [i for i in ids if i == "whisper-1" or ("transcribe" in i and not any(s in i for s in skip))]


# ---------------------------------------------------------------------------
# Scoring
# ---------------------------------------------------------------------------


def number_values(text: str) -> Counter:
    return Counter(h.quarters for h in numbers.parse_text(text))


def product_ids(text: str) -> Counter:
    n = normalize(text)
    found: Counter = Counter()
    i = 0
    while i < len(n.tokens):
        hit = lexicon.lookup_tokens(n.tokens, i) or lexicon.lookup_tokens(n.roman, i)
        if hit:
            if hit[0].kind == "product":
                found[hit[0].id] += 1
            i += hit[1]
        else:
            i += 1
    return found


def customer_id(text: str) -> str | None:
    c = parse(text).customer
    return c.match_id if c else None


def draft_key(text: str) -> tuple:
    r = parse(text)
    return (
        r.intent,
        r.customer.match_id if r.customer else None,
        r.payment.amount_paise if r.payment else None,
        r.payment.mode if r.payment else None,
        tuple((i.product_id, i.qty, i.unit) for i in r.items),
    )


def overlap(ref: Counter, hyp: Counter) -> tuple[int, int]:
    return sum((ref & hyp).values()), sum(ref.values())


@dataclass
class Run:
    rec: Recording
    model: str
    setting: str
    text: str = ""
    ms: int = 0
    error: str = ""
    numbers: tuple[int, int] = (0, 0)
    names: tuple[int, int] = (0, 0)
    products: tuple[int, int] = (0, 0)
    script: str = ""
    script_kept: bool = False
    draft_match: bool = False


def score(run: Run) -> Run:
    ref, hyp = run.rec.reference, run.text
    run.numbers = overlap(number_values(ref), number_values(hyp))
    ref_name = customer_id(ref)
    run.names = (int(ref_name is not None and customer_id(hyp) == ref_name), int(ref_name is not None))
    run.products = overlap(product_ids(ref), product_ids(hyp))
    run.script = detect_script(hyp)
    run.script_kept = run.script == detect_script(ref)
    run.draft_match = draft_key(hyp) == draft_key(ref)
    return run


@dataclass
class Summary:
    model: str
    setting: str
    runs: list[Run] = field(default_factory=list)

    def _sum(self, attr: str) -> tuple[int, int]:
        ok = [r for r in self.runs if not r.error]
        return sum(getattr(r, attr)[0] for r in ok), sum(getattr(r, attr)[1] for r in self.runs)

    @property
    def ok_runs(self) -> list[Run]:
        return [r for r in self.runs if not r.error]

    def pct(self, attr: str) -> float:
        got, total = self._sum(attr)
        return 100.0 * got / total if total else 100.0

    def rate(self, flag: str) -> float:
        return 100.0 * sum(getattr(r, flag) for r in self.ok_runs) / len(self.runs) if self.runs else 0.0

    @property
    def median_ms(self) -> int:
        times = [r.ms for r in self.ok_runs]
        return int(statistics.median(times)) if times else 0

    @property
    def errors(self) -> int:
        return sum(bool(r.error) for r in self.runs)

    def rank(self) -> tuple:
        # What decides the ledger first: numbers and names, then products, script, the draft, then speed.
        return (self.pct("numbers"), self.pct("names"), self.pct("products"), self.rate("script_kept"),
                self.rate("draft_match"), -self.errors, -self.median_ms)


# ---------------------------------------------------------------------------
# Run and report
# ---------------------------------------------------------------------------


def run_all(recs: list[Recording], models: list[str]) -> list[Summary]:
    from app.providers.base import ProviderError
    from app.providers.stt import openai as stt

    words = vocabulary()
    summaries = []
    for model in models:
        for setting in SETTINGS:
            s = Summary(model, setting)
            for rec in recs:
                run = Run(rec, model, setting)
                started = time.perf_counter()
                try:
                    t = stt.transcribe(
                        rec.path.read_bytes(), rec.path.name, rec.chip, words,
                        model=model, send_language=setting == "chip language",
                    )
                    run.text = t.text
                except ProviderError as exc:
                    run.error = f"{exc.reason}:{exc.detail}"
                run.ms = int((time.perf_counter() - started) * 1000)
                s.runs.append(score(run) if not run.error else run)
                print(f"  {model:28} {setting:14} {rec.path.name:28} {run.ms:6d} ms  {run.error or 'ok'}", flush=True)
            summaries.append(s)
    return summaries


def frac(t: tuple[int, int]) -> str:
    return f"{t[0]}/{t[1]}"


def report(recs: list[Recording], summaries: list[Summary], best: Summary) -> str:
    now = datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M %Z")
    langs = Counter(r.lang for r in recs)
    lines = [
        "# Transcription model evaluation (A3.3)",
        "",
        f"Run on {now} with `backend/scripts/stt_eval.py`. {len(recs)} recordings "
        f"({', '.join(f'{k}: {v}' for k, v in sorted(langs.items()))}; {sum(r.noisy for r in recs)} with a fan or TV).",
        "",
        "Each recording ran through each model with no `language` value and with the language chip. Scores put "
        "what decides the ledger first: **numbers**, then **customer names**, **product words**, **script kept** "
        "(the output is in the same script as the correct text), the **draft match** (the rule parser gives the "
        "same draft from the transcript as from the correct text), then the median time.",
        "",
        "## Results",
        "",
        "| Model | Setting | Numbers | Names | Products | Script kept | Draft match | Median ms | Errors |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for s in sorted(summaries, key=Summary.rank, reverse=True):
        lines.append(
            f"| `{s.model}` | {s.setting} | {s.pct('numbers'):.0f}% | {s.pct('names'):.0f}% | {s.pct('products'):.0f}% "
            f"| {s.rate('script_kept'):.0f}% | {s.rate('draft_match'):.0f}% | {s.median_ms} | {s.errors} |"
        )
    lines += [
        "",
        "## Decision",
        "",
        f"Default model: **`{best.model}`**, {best.setting}. It ranks first on numbers, names and products "
        f"({best.pct('numbers'):.0f}% / {best.pct('names'):.0f}% / {best.pct('products'):.0f}%), with a draft match of "
        f"{best.rate('draft_match'):.0f}% and a median of {best.median_ms} ms.",
        f"`config.DEFAULT_TRANSCRIPTION_MODEL` is `{best.model}`; `providers/stt/openai.SEND_LANGUAGE` is "
        f"`{best.setting == 'chip language'}`.",
        "",
        "## Each recording",
        "",
        "| Recording | Model | Setting | Numbers | Name | Products | Script | Draft | ms | Transcript |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for s in summaries:
        for r in s.runs:
            text = r.error or r.text.replace("|", "\\|")
            lines.append(
                f"| {r.rec.path.name} | `{r.model}` | {r.setting} | {frac(r.numbers)} | {frac(r.names)} | "
                f"{frac(r.products)} | {r.script} | {'yes' if r.draft_match else 'no'} | {r.ms} | {text} |"
            )
    return "\n".join(lines) + "\n"


def set_default(best: Summary) -> None:
    src = CONFIG.read_text(encoding="utf-8")
    src = re.sub(
        r'^DEFAULT_TRANSCRIPTION_MODEL = ".*"$',
        f'DEFAULT_TRANSCRIPTION_MODEL = "{best.model}"  # chosen in docs/stt-eval.md (A3.3)',
        src, count=1, flags=re.M,
    )
    CONFIG.write_text(src, encoding="utf-8")
    client = STT_CLIENT.read_text(encoding="utf-8")
    client = re.sub(r"^SEND_LANGUAGE = (True|False)$", f"SEND_LANGUAGE = {best.setting == 'chip language'}",
                    client, count=1, flags=re.M)
    STT_CLIENT.write_text(client, encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--audio-dir", type=Path, default=AUDIO_DIR)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--models", nargs="*", help="models to test; default: every transcription model the key lists")
    ap.add_argument("--list-models", action="store_true", help="print the transcription models and stop")
    ap.add_argument("--dry-run", action="store_true", help="check the recordings and stop; no API calls")
    ap.add_argument("--set-default", action="store_true", help="write the winner to config.py")
    args = ap.parse_args()

    load_dotenv(REPO / ".env")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    if not args.list_models:
        recs, problems = find_recordings(args.audio_dir)
        for p in problems:
            print(f"warning: {p}")
        print(f"{len(recs)} recordings in {args.audio_dir}")
        if args.dry_run:
            if not recs:
                print(f"No recordings yet; see {args.audio_dir / 'README.md'}.")
            for r in recs:
                print(f"  {r.path.name:28} {r.lang:9} {'noisy' if r.noisy else 'quiet':6} {r.reference}")
            return 0 if recs else 1
        if not recs:
            print(f"No recordings. Add <lang>_<nn>.<ext> files with a .txt each; see {args.audio_dir / 'README.md'}.")
            return 1

    if not os.environ.get("OPENAI_API_KEY"):
        print("OPENAI_API_KEY is not set (environment or .env).")
        return 1
    from app.config import get_settings
    from app.providers.stt.openai import _client

    client = _client(get_settings())
    models = args.models or transcription_models(client)
    print("transcription models:", ", ".join(models) or "none")
    if args.list_models:
        return 0

    summaries = run_all(recs, models)
    best = max(summaries, key=Summary.rank)
    args.out.write_text(report(recs, summaries, best), encoding="utf-8")
    print(f"wrote {args.out}; best: {best.model} ({best.setting})")
    if args.set_default:
        set_default(best)
        print(f"set DEFAULT_TRANSCRIPTION_MODEL = {best.model!r}, SEND_LANGUAGE = {best.setting == 'chip language'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
