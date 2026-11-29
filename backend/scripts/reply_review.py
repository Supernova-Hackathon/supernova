"""Write docs/reply-review.md: every reply in the four forms, for the native-speaker read (task B5.2).

    cd backend
    python scripts/reply_review.py

The sheet is made from the live templates in app/understand/replies.py, filled with sample values in
the same form, so a reader sees the sentence as the shopkeeper hears it. Run it again after a fix.
"""

from __future__ import annotations

import json
import string
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from app.contracts.models import Draft  # noqa: E402
from app.understand import replies  # noqa: E402

OUT = BACKEND.parent / "docs" / "reply-review.md"
NAMES = {"gu-Latn": "Ramesh bhai", "gu-Gujr": "રમેશભાઈ", "hi": "रमेश भाई", "en": "Ramesh bhai"}
ALIASES = ["ramesh bhai", "રમેશભાઈ", "रमेश भाई"]
TITLES = {"gu-Latn": "Gujarati (romanized)", "gu-Gujr": "Gujarati script", "hi": "Hindi", "en": "English"}


def sample(field: str, lang: str) -> str:
    if field in {"amount", "balance", "cash", "given"}:
        return "₹4,500"
    if field in {"alt", "upi", "collected"}:
        return "₹850"
    if field in {"who", "name"}:
        return NAMES[lang]
    if field == "options":
        return replies.choose(["Ramesh Patel", "Ramesh Shah"], lang).rstrip("?")
    if field == "product":
        return replies.product_word("p_oil", lang)
    if field == "unit":
        return replies.UNIT_WORDS["peti"][lang]
    if field == "base":
        return replies._BASE["g"][lang]
    if field in {"qty", "count"}:
        return "2"
    if field in {"left", "items"}:
        return replies.qty_unit(2, "peti", lang)
    if field == "when":
        return replies.days_ago(3, lang)
    if field == "mode":
        return replies._MODE["cash"][lang]
    return f"{{{field}}}"


def filled(key: str, lang: str) -> str:
    """The reply as the app says it: through replies.say, with {who} as the questions use it."""
    template = replies.T[key][lang]
    fields = {f for _, f, _, _ in string.Formatter().parse(template) if f}
    values = {f: sample(f, lang) for f in fields}
    if key.startswith("ask.") and "who" in values:
        values["who"] = replies._who_prefix(NAMES[lang], lang)
    return replies.say(key, lang, **values)


def main() -> int:
    hero = Draft.model_validate(json.loads((BACKEND / "app" / "fixtures" / "hero_draft.json").read_text(encoding="utf-8")))
    lines = [
        "# Reply review (B5.2)",
        "",
        "Every reply the app speaks, in the four forms, with sample values. Made by",
        "`backend/scripts/reply_review.py` from `backend/app/understand/replies.py` — run it again after a fix.",
        "",
        "**For the Gujarati and the Hindi speaker:** read each row aloud. Mark a reply that sounds wrong, mixes",
        "two languages by mistake, or that a shopkeeper would not say. \"UPI\" stays in Latin letters on purpose.",
        "Write the fix in the last column, or tell Person B.",
        "",
        "## The hero read-back",
        "",
    ]
    for lang in replies.FORMS:
        text = replies.confirm(hero.model_copy(update={"language": lang}), aliases=ALIASES)
        lines.append(f"- **{TITLES[lang]}:** {text}")
    for lang in replies.FORMS:
        lines += ["", f"## {TITLES[lang]}", "", "| Reply | Text | OK? / fix |", "|---|---|---|"]
        for key in replies.T:
            lines.append(f"| `{key}` | {filled(key, lang)} | |")
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {OUT.relative_to(BACKEND.parent)} ({len(replies.T)} replies x {len(replies.FORMS)} forms)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
