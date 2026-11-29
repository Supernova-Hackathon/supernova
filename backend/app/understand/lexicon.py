"""Product, unit, direction and payment-mode words in three scripts (task B1.4).

    >>> lookup("તેલ").id, lookup("tel").id
    ('p_oil', 'p_oil')

Pack sizes (how many kg in a bori) live in the product item (`packUnits`), never here.
Product IDs and aliases follow `app/fixtures/seed.json` (Person A).
Add each real word from `reference/utterances-raw.txt` once the team writes it.
"""

from __future__ import annotations

from dataclasses import dataclass

from .normalize import normalize

PRODUCTS: dict[str, tuple[str, ...]] = {
    "p_oil": ("tel", "તેલ", "तेल", "oil", "tael"),
    "p_rice": ("chokha", "chokhaa", "ચોખા", "chaval", "chawal", "chaawal", "चावल", "rice"),
    "p_atta": ("lot", "લોટ", "atta", "aata", "aataa", "aato", "આટો", "आटा", "flour"),
    "p_sugar": ("khand", "ખાંડ", "chini", "cheeni", "चीनी", "sugar", "shakkar", "शक्कर", "sakar", "સાકર"),
    "p_biscuit": (
        "biscuit", "biscuits", "biskit", "biskut", "biskoot", "બિસ્કિટ", "બિસ્કીટ", "बिस्कुट", "बिस्किट",
    ),
    "p_milk": ("dudh", "doodh", "દૂધ", "દુધ", "दूध", "milk"),
}

UNITS: dict[str, tuple[str, ...]] = {
    "peti": ("peti", "petti", "box", "boxes", "khokho", "khokha", "carton", "cartons", "પેટી", "બોક્સ", "ખોખો", "पेटी", "खोखा", "बॉक्स", "बक्सा"),
    "bori": ("bori", "boriya", "bag", "bags", "thelo", "thela", "thaila", "બોરી", "થેલો", "थैला", "बोरी"),
    "kg": ("kilo", "kilos", "kg", "kgs", "કિલો", "किलो"),
    "gram": ("gram", "grams", "gm", "gms", "ગ્રામ", "ग्राम"),
    "litre": ("litre", "litres", "liter", "liters", "ltr", "લીટર", "लीटर"),
    "packet": ("packet", "packets", "paket", "pakit", "પેકેટ", "पैकेट", "पाकेट"),
    "dabba": ("dabba", "dabbo", "dabbu", "dibba", "ડબ્બો", "ડબ્બા", "डिब्बा", "डब्बा"),
    "piece": ("nang", "piece", "pieces", "pcs", "pc", "નંગ", "नग", "पीस"),
}

# PLAN.md section 6.4. "aapya" is read as a payment in (the Prompt's reading, see the known ambiguity).
DIRECTIONS: dict[str, tuple[str, ...]] = {
    "payment_in": (
        "jama", "aapya", "aavya", "malya", "payment", "paid", "received",
        "જમા", "આપ્યા", "આવ્યા", "મળ્યા", "जमा", "दिए", "दिये", "मिले", "diye", "mile",
    ),
    "credit": (
        "udhaar", "credit", "khate", "baaki ma", "baki ma", "udhaar ma",
        "ઉધાર", "ખાતે", "બાકી માં", "उधार", "खाते",
    ),
}

MODES: dict[str, tuple[str, ...]] = {
    "cash": ("cash", "rokda", "rokdaa", "rokad", "રોકડા", "રોકડ", "nakad", "nagad", "नकद", "नगद", "कैश"),
    "upi": (
        "gpay", "googlepay", "google pay", "phonepe", "phone pe", "paytm", "upi", "online",
        "ઓનલાઇન", "ઓનલાઈન", "ऑनलाइन", "ओनलाइन",
    ),
}


@dataclass(frozen=True)
class LexEntry:
    kind: str  # product | unit | direction | mode
    id: str  # p_oil | peti | payment_in | cash ...
    key: str  # the normalized alias that matched


def key(word: str) -> str:
    """The form a word takes after the normalizer: lower case, no nukta, variants joined."""
    return " ".join(normalize(word).tokens)


def _build() -> dict[str, LexEntry]:
    table: dict[str, LexEntry] = {}
    for kind, groups in (("product", PRODUCTS), ("unit", UNITS), ("direction", DIRECTIONS), ("mode", MODES)):
        for ident, aliases in groups.items():
            for alias in aliases:
                k = key(alias)
                if k in table and table[k].id != ident:
                    raise ValueError(f"alias {alias!r} is both {table[k].id} and {ident}")
                table[k] = LexEntry(kind, ident, k)
    return table


TABLE = _build()
MAX_WORDS = max(len(k.split()) for k in TABLE)


def lookup(word: str) -> LexEntry | None:
    """One word or a short phrase → its entry, or None."""
    return TABLE.get(key(word))


def lookup_tokens(tokens: list[str], i: int) -> tuple[LexEntry, int] | None:
    """Longest entry that starts at normalized token i. Returns (entry, tokens used)."""
    for size in range(min(MAX_WORDS, len(tokens) - i), 0, -1):
        entry = TABLE.get(" ".join(tokens[i : i + size]))
        if entry:
            return entry, size
    return None


def aliases(kind: str) -> dict[str, list[str]]:
    """id → normalized aliases for one kind; the matcher uses it for fuzzy product matching."""
    out: dict[str, list[str]] = {}
    for k, entry in TABLE.items():
        if entry.kind == kind:
            out.setdefault(entry.id, []).append(k)
    return out
