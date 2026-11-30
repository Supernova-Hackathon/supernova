"""Reply strings in four forms: gu-Latn, gu-Gujr, hi (Devanagari) and en (task B2.4).

The dialog decides the action; this file only says it. Words follow the Prompt submission:
jama, udhaar, baaki, "Sahi chhe?", "Save thai gayu". Every reply stays under 20 words.

    >>> money(125000)
    '₹1,250'
    >>> money(12500000)
    '₹1,25,000'
"""

from __future__ import annotations

from typing import Iterable

from app.contracts.models import Draft, DraftLine

FORMS = ("gu-Latn", "gu-Gujr", "hi", "en")

# ---------------------------------------------------------------------------
# Money and words
# ---------------------------------------------------------------------------


def money(paise: int) -> str:
    """Indian grouping, whole rupees when exact: ₹4,500 · ₹1,25,000 · ₹12.50."""
    sign = "-" if paise < 0 else ""
    rupees, rest = divmod(abs(paise), 100)
    digits = str(rupees)
    if len(digits) > 3:
        head, tail = digits[:-3], digits[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        digits = ",".join(groups + [tail])
    return f"{sign}₹{digits}" + (f".{rest:02d}" if rest else "")


PRODUCT_WORDS: dict[str, dict[str, str]] = {
    "p_oil": {"gu-Latn": "tel", "gu-Gujr": "તેલ", "hi": "तेल", "en": "oil"},
    "p_rice": {"gu-Latn": "chokha", "gu-Gujr": "ચોખા", "hi": "चावल", "en": "rice"},
    "p_atta": {"gu-Latn": "lot", "gu-Gujr": "લોટ", "hi": "आटा", "en": "atta"},
    "p_sugar": {"gu-Latn": "khand", "gu-Gujr": "ખાંડ", "hi": "चीनी", "en": "sugar"},
    "p_biscuit": {"gu-Latn": "biscuit", "gu-Gujr": "બિસ્કિટ", "hi": "बिस्कुट", "en": "biscuits"},
    "p_milk": {"gu-Latn": "dudh", "gu-Gujr": "દૂધ", "hi": "दूध", "en": "milk"},
}

UNIT_WORDS: dict[str, dict[str, str]] = {
    "peti": {"gu-Latn": "peti", "gu-Gujr": "પેટી", "hi": "पेटी", "en": "carton"},
    "bori": {"gu-Latn": "bori", "gu-Gujr": "બોરી", "hi": "बोरी", "en": "bag"},
    "kg": {"gu-Latn": "kilo", "gu-Gujr": "કિલો", "hi": "किलो", "en": "kg"},
    "gram": {"gu-Latn": "gram", "gu-Gujr": "ગ્રામ", "hi": "ग्राम", "en": "g"},
    "litre": {"gu-Latn": "litre", "gu-Gujr": "લીટર", "hi": "लीटर", "en": "litre"},
    "packet": {"gu-Latn": "packet", "gu-Gujr": "પેકેટ", "hi": "पैकेट", "en": "packet"},
    "dabba": {"gu-Latn": "dabba", "gu-Gujr": "ડબ્બા", "hi": "डिब्बा", "en": "tin"},
    "piece": {"gu-Latn": "nang", "gu-Gujr": "નંગ", "hi": "पीस", "en": "piece"},
}

_EN_PLURAL = {"carton", "bag", "packet", "tin", "piece", "litre"}


def form(language: str | None) -> str:
    return language if language in FORMS else "gu-Latn"


def product_word(product_id: str | None, lang: str, fallback: str | None = None) -> str:
    return PRODUCT_WORDS.get(product_id or "", {}).get(lang) or fallback or (product_id or "")


def qty_unit(qty: int, unit: str | None, lang: str) -> str:
    word = UNIT_WORDS.get(unit or "", {}).get(lang, unit or "")
    if lang == "en" and qty != 1 and word in _EN_PLURAL:
        word += "s"
    return f"{qty} {word}".strip()


_SCRIPT = {"gu-Gujr": (0x0A80, 0x0AFF), "hi": (0x0900, 0x097F)}


def address(name: str, lang: str, aliases: Iterable[str] = ()) -> str:
    """How the reply names a customer: "Ramesh Bhai" → "Ramesh bhai" in romanized forms, and the
    longest alias in the script of the reply for gu-Gujr and hi ("રમેશભાઈ", "रमेश भाई")."""
    if lang in _SCRIPT:
        lo, hi_ = _SCRIPT[lang]
        in_script = [a for a in aliases if a and all(lo <= ord(c) <= hi_ for c in a if not c.isspace())]
        if in_script:
            return max(in_script, key=len)
    if lang in ("gu-Latn", "en"):
        parts = name.split()
        if len(parts) > 1 and parts[-1].lower() in {"bhai", "ben", "bhabhi", "kaka"}:
            parts[-1] = parts[-1].lower()
        return " ".join(parts)
    return name


# ---------------------------------------------------------------------------
# Templates — one dict per action, keyed by form
# ---------------------------------------------------------------------------

T: dict[str, dict[str, str]] = {
    "repeat": {
        "gu-Latn": "Maaf karjo, awaaj barabar sambhlayo nathi. Farithi bolo.",
        "gu-Gujr": "માફ કરજો, અવાજ બરાબર સંભળાયો નથી. ફરીથી બોલો.",
        "hi": "माफ़ कीजिए, आवाज़ ठीक से सुनाई नहीं दी. फिर से बोलिए.",
        "en": "Sorry, I did not hear that clearly. Please say it again.",
    },
    # ask(field) — one question per turn
    "ask.customer": {
        "gu-Latn": "Kona khata ma lakhu? Customer nu naam bolo.",
        "gu-Gujr": "કોના ખાતામાં લખું? ગ્રાહકનું નામ બોલો.",
        "hi": "किसके खाते में लिखूं? ग्राहक का नाम बोलिए.",
        "en": "Which customer is this for?",
    },
    "ask.amount": {
        "gu-Latn": "{who}ketla rupiya?",
        "gu-Gujr": "{who}કેટલા રૂપિયા?",
        "hi": "{who}कितने रुपये?",
        "en": "{who}how much money?",
    },
    "ask.items": {
        "gu-Latn": "{who}kai item ane ketli quantity aapi?",
        "gu-Gujr": "{who}કઈ વસ્તુ અને કેટલી આપી?",
        "hi": "{who}कौन सा सामान और कितनी मात्रा दी?",
        "en": "{who}which item, and how much?",
    },
    "ask.qty": {
        "gu-Latn": "Ketlu {product}?",
        "gu-Gujr": "કેટલું {product}?",
        "hi": "कितना {product}?",
        "en": "How much {product}?",
    },
    "ask.pack_size": {
        "gu-Latn": "1 {unit} {product} ketla {base}?",
        "gu-Gujr": "1 {unit} {product} કેટલા {base}?",
        "hi": "1 {unit} {product} में कितने {base}?",
        "en": "How many {base} in 1 {unit} of {product}?",
    },
    "ask.price": {
        "gu-Latn": "{product} no bhav nathi. Stock ma bhav lakho.",
        "gu-Gujr": "{product} નો ભાવ નથી. સ્ટોક માં ભાવ લખો.",
        "hi": "{product} का भाव नहीं है. स्टॉक में भाव लिखिए.",
        "en": "{product} has no price. Please set its price on the Stock page.",
    },
    "ask.uncertain_amount": {
        "gu-Latn": "Tame {amount} kidhu? Sachi rakam bolo.",
        "gu-Gujr": "તમે {amount} કીધું? સાચી રકમ બોલો.",
        "hi": "आपने {amount} कहा? सही रकम बोलिए.",
        "en": "Did you say {amount}? Please say the amount again.",
    },
    "ask.amount_or": {
        "gu-Latn": "Tame {amount} kidhu ke {alt}?",
        "gu-Gujr": "તમે {amount} કીધું કે {alt}?",
        "hi": "आपने {amount} कहा या {alt}?",
        "en": "Did you say {amount} or {alt}?",
    },
    "ask.uncertain_qty": {
        "gu-Latn": "{product} ketlu? Farithi quantity bolo.",
        "gu-Gujr": "{product} કેટલું? ફરીથી જથ્થો બોલો.",
        "hi": "{product} कितना? फिर से मात्रा बोलिए.",
        "en": "How much {product}? Please say the quantity again.",
    },
    "ask.uncertain_product": {
        "gu-Latn": "Kai vastu? {product} sahi chhe?",
        "gu-Gujr": "કઈ વસ્તુ? {product} બરાબર છે?",
        "hi": "कौन सा सामान? {product} सही है?",
        "en": "Which item? Is it {product}?",
    },
    "ask.reject": {
        "gu-Latn": "Shu badalvu chhe? Farithi bolo.",
        "gu-Gujr": "શું બદલવું છે? ફરીથી બોલો.",
        "hi": "क्या बदलना है? फिर से बोलिए.",
        "en": "What should I change? Please say it again.",
    },
    "ask.field": {
        "gu-Latn": "Aa vigat farithi bolo.",
        "gu-Gujr": "આ વિગત ફરીથી બોલો.",
        "hi": "यह जानकारी फिर से बोलिए.",
        "en": "Please say this detail again.",
    },
    "choose": {
        "gu-Latn": "{options}?",
        "gu-Gujr": "{options}?",
        "hi": "{options}?",
        "en": "{options}?",
    },
    "new_customer": {
        "gu-Latn": "Navo customer '{name}' banavu?",
        "gu-Gujr": "નવો ગ્રાહક '{name}' બનાવું?",
        "hi": "नया ग्राहक '{name}' बनाऊं?",
        "en": "Add '{name}' as a new customer?",
    },
    "open_field_for_typing": {
        "gu-Latn": "Aa vigat card par type karo.",
        "gu-Gujr": "આ વિગત કાર્ડ પર ટાઇપ કરો.",
        "hi": "यह जानकारी कार्ड पर टाइप कीजिए.",
        "en": "Please type this detail on the card.",
    },
    # confirm — the full read-back
    "confirm.balance": {
        "gu-Latn": "Baaki {balance} thase. Sahi chhe?",
        "gu-Gujr": "બાકી {balance} થશે. બરાબર છે?",
        "hi": "बाकी {balance} होगा. सही है?",
        "en": "Balance will be {balance}. Is that right?",
    },
    "confirm.advance": {
        "gu-Latn": "{balance} advance jama thase. Sahi chhe?",
        "gu-Gujr": "{balance} એડવાન્સ જમા થશે. બરાબર છે?",
        "hi": "{balance} एडवांस जमा होगा. सही है?",
        "en": "{balance} will be in advance. Is that right?",
    },
    "confirm.plain": {
        "gu-Latn": "Sahi chhe?",
        "gu-Gujr": "બરાબર છે?",
        "hi": "सही है?",
        "en": "Is that right?",
    },
    # B4.3: "Stock ma 1 j peti chhe. Chhata save karu?"
    "confirm.low_stock": {
        "gu-Latn": "Stock ma {qty} j {unit} chhe. Chhata save karu?",
        "gu-Gujr": "સ્ટોકમાં {qty} જ {unit} છે. છતાં સેવ કરું?",
        "hi": "स्टॉक में {qty} ही {unit} है. फिर भी सेव करूं?",
        "en": "Only {qty} {unit} in stock. Save anyway?",
    },
    "line.payment": {
        "gu-Latn": "{amount}{mode} jama",
        "gu-Gujr": "{amount}{mode} જમા",
        "hi": "{amount}{mode} जमा",
        "en": "{amount}{mode} paid",
    },
    "line.credit_sale": {
        "gu-Latn": "{qty} {product} udhaar, {amount}",
        "gu-Gujr": "{qty} {product} ઉધાર, {amount}",
        "hi": "{qty} {product} उधार, {amount}",
        "en": "{qty} {product} on credit, {amount}",
    },
    "line.cash_sale": {
        "gu-Latn": "{qty} {product} vechya, {amount}{mode}",
        "gu-Gujr": "{qty} {product} વેચ્યા, {amount}{mode}",
        "hi": "{qty} {product} बेचा, {amount}{mode}",
        "en": "{qty} {product} sold, {amount}{mode}",
    },
    "line.restock": {
        "gu-Latn": "{qty} {product} aavya",
        "gu-Gujr": "{qty} {product} આવ્યા",
        "hi": "{qty} {product} आया",
        "en": "{qty} {product} received",
    },
    "saved": {
        "gu-Latn": "Save thai gayu.",
        "gu-Gujr": "સેવ થઈ ગયું.",
        "hi": "सेव हो गया.",
        "en": "Saved.",
    },
    "saved.balance": {
        "gu-Latn": "Save thai gayu. {who} nu baaki {balance}.",
        "gu-Gujr": "સેવ થઈ ગયું. {who}નું બાકી {balance}.",
        "hi": "सेव हो गया. {who} का बाकी {balance}.",
        "en": "Saved. {who} now owes {balance}.",
    },
    "saved.advance": {
        "gu-Latn": "Save thai gayu. {who} nu {balance} advance jama.",
        "gu-Gujr": "સેવ થઈ ગયું. {who}નું {balance} એડવાન્સ જમા.",
        "hi": "सेव हो गया. {who} का {balance} एडवांस जमा.",
        "en": "Saved. {who} has {balance} in advance.",
    },
    "answer.balance": {
        "gu-Latn": "{who} nu baaki {balance} chhe.",
        "gu-Gujr": "{who}નું બાકી {balance} છે.",
        "hi": "{who} का बाकी {balance} है.",
        "en": "{who} owes {balance}.",
    },
    "answer.advance": {
        "gu-Latn": "{who} nu {balance} advance jama chhe.",
        "gu-Gujr": "{who}નું {balance} એડવાન્સ જમા છે.",
        "hi": "{who} का {balance} एडवांस जमा है.",
        "en": "{who} has {balance} in advance.",
    },
    "answer.zero": {
        "gu-Latn": "{who} nu kai baaki nathi.",
        "gu-Gujr": "{who}નું કંઈ બાકી નથી.",
        "hi": "{who} का कुछ बाकी नहीं है.",
        "en": "{who} owes nothing.",
    },
    "answer.stock": {
        "gu-Latn": "{product} {left} bachyu chhe.",
        "gu-Gujr": "{product} {left} બચ્યું છે.",
        "hi": "{product} {left} बचा है.",
        "en": "{left} of {product} left.",
    },
    # B4.1: "Aaje ₹3,200 cash, ₹1,100 UPI, ₹3,700 udhaar aapyu, 12 entry."
    "answer.day": {
        "gu-Latn": "Aaje {cash} cash, {upi} UPI, {given} udhaar aapyu, {count} entry.",
        "gu-Gujr": "આજે {cash} રોકડા, {upi} UPI, {given} ઉધાર આપ્યું, {count} એન્ટ્રી.",
        "hi": "आज {cash} नकद, {upi} UPI, {given} उधार दिया, {count} एंट्री.",
        "en": "Today {cash} cash, {upi} UPI, {given} given on credit, {count} entries.",
    },
    "answer.day_cash": {
        "gu-Latn": "Aaje {cash} cash aavya.",
        "gu-Gujr": "આજે {cash} રોકડા આવ્યા.",
        "hi": "आज {cash} नकद आए.",
        "en": "Today {cash} came in cash.",
    },
    "answer.day_upi": {
        "gu-Latn": "Aaje {upi} UPI ma aavya.",
        "gu-Gujr": "આજે {upi} UPI માં આવ્યા.",
        "hi": "आज {upi} UPI में आए.",
        "en": "Today {upi} came by UPI.",
    },
    "answer.day_credit": {
        "gu-Latn": "Aaje {given} udhaar aapyu, {collected} udhaar paachu aavyu.",
        "gu-Gujr": "આજે {given} ઉધાર આપ્યું, {collected} ઉધાર પાછું આવ્યું.",
        "hi": "आज {given} उधार दिया, {collected} उधार वापस आया.",
        "en": "Today {given} given on credit, {collected} collected.",
    },
    "answer.sold": {
        "gu-Latn": "Aaje vechayu: {items}.",
        "gu-Gujr": "આજે વેચાયું: {items}.",
        "hi": "आज बिका: {items}.",
        "en": "Sold today: {items}.",
    },
    "answer.sold_none": {
        "gu-Latn": "Aaje haji kai vechayu nathi.",
        "gu-Gujr": "આજે હજી કંઈ વેચાયું નથી.",
        "hi": "आज अभी कुछ नहीं बिका.",
        "en": "Nothing sold today yet.",
    },
    # B4.4 — facts only, never a recommendation (PLAN.md section 9, rule 7)
    "advice.refuse": {
        "gu-Latn": "Aa nirnay tamaro chhe.",
        "gu-Gujr": "આ નિર્ણય તમારો છે.",
        "hi": "यह फ़ैसला आपका है.",
        "en": "That decision is yours.",
    },
    "advice.last_payment": {
        "gu-Latn": "Chhelli payment {when}, {amount}.",
        "gu-Gujr": "છેલ્લી ચુકવણી {when}, {amount}.",
        "hi": "पिछला भुगतान {when}, {amount}.",
        "en": "Last payment {when}, {amount}.",
    },
    "advice.no_payment": {
        "gu-Latn": "Haji koi payment nathi.",
        "gu-Gujr": "હજી કોઈ ચુકવણી નથી.",
        "hi": "अभी तक कोई भुगतान नहीं.",
        "en": "No payment yet.",
    },
    "advice.no_customer": {
        "gu-Latn": "Customer nu naam sathe farithi puchho.",
        "gu-Gujr": "ગ્રાહકના નામ સાથે ફરીથી પૂછો.",
        "hi": "ग्राहक के नाम के साथ फिर से पूछिए.",
        "en": "Please ask again with the customer's name.",
    },
    "cancelled": {
        "gu-Latn": "Thik chhe, entry cancel kari.",
        "gu-Gujr": "ઠીક છે, એન્ટ્રી કેન્સલ કરી.",
        "hi": "ठीक है, एंट्री कैंसल की.",
        "en": "Okay, the entry is cancelled.",
    },
    "undone": {
        "gu-Latn": "Chhelli entry cancel thai gai.",
        "gu-Gujr": "છેલ્લી એન્ટ્રી કેન્સલ થઈ ગઈ.",
        "hi": "पिछली एंट्री कैंसल हो गई.",
        "en": "The last entry is cancelled.",
    },
    "error.duplicate": {
        "gu-Latn": "Aa entry hamna j save thai chhe.",
        "gu-Gujr": "આ એન્ટ્રી હમણાં જ સેવ થઈ છે.",
        "hi": "यह एंट्री अभी सेव हो चुकी है.",
        "en": "This entry was just saved.",
    },
    "error.conflict": {
        "gu-Latn": "Hisaab badlai gayo. Farithi try karo.",
        "gu-Gujr": "હિસાબ બદલાઈ ગયો. ફરીથી પ્રયત્ન કરો.",
        "hi": "हिसाब बदल गया. फिर से कोशिश कीजिए.",
        "en": "The account changed. Please try again.",
    },
    "error.expired": {
        "gu-Latn": "Aa entry juni thai gai. Farithi bolo.",
        "gu-Gujr": "આ એન્ટ્રી જૂની થઈ ગઈ. ફરીથી બોલો.",
        "hi": "यह एंट्री पुरानी हो गई. फिर से बोलिए.",
        "en": "This entry expired. Please say it again.",
    },
    "error.nothing_to_confirm": {
        "gu-Latn": "Save karva mate kai nathi. Entry bolo.",
        "gu-Gujr": "સેવ કરવા માટે કંઈ નથી. એન્ટ્રી બોલો.",
        "hi": "सेव करने के लिए कुछ नहीं है. एंट्री बोलिए.",
        "en": "There is nothing to save. Please say the entry.",
    },
    "error.nothing_to_undo": {
        "gu-Latn": "Cancel karva mate koi entry nathi.",
        "gu-Gujr": "કેન્સલ કરવા માટે કોઈ એન્ટ્રી નથી.",
        "hi": "कैंसल करने के लिए कोई एंट्री नहीं है.",
        "en": "There is no entry to cancel.",
    },
    "error.undo_too_old": {
        "gu-Latn": "Chhelli entry 5 minute thi juni chhe. Cancel nahi thay.",
        "gu-Gujr": "છેલ્લી એન્ટ્રી 5 મિનિટથી જૂની છે. કેન્સલ નહીં થાય.",
        "hi": "पिछली एंट्री 5 मिनट से पुरानी है. कैंसल नहीं होगी.",
        "en": "The last entry is older than 5 minutes. It cannot be cancelled.",
    },
    "error.already_reversed": {
        "gu-Latn": "Chhelli entry pehla j cancel thai chhe.",
        "gu-Gujr": "છેલ્લી એન્ટ્રી પહેલાં જ કેન્સલ થઈ છે.",
        "hi": "पिछली एंट्री पहले ही कैंसल हो चुकी है.",
        "en": "The last entry is already cancelled.",
    },
}

_OR = {"gu-Latn": " ke ", "gu-Gujr": " કે ", "hi": " या ", "en": " or "}
_MODE = {
    "cash": {"gu-Latn": " cash", "gu-Gujr": " રોકડા", "hi": " नकद", "en": " in cash"},
    "upi": {"gu-Latn": " UPI", "gu-Gujr": " UPI", "hi": " UPI", "en": " by UPI"},
}
_BASE = {
    "g": {"gu-Latn": "kilo", "gu-Gujr": "કિલો", "hi": "किलो", "en": "kg"},
    "ml": {"gu-Latn": "litre", "gu-Gujr": "લીટર", "hi": "लीटर", "en": "litres"},
    "piece": {"gu-Latn": "nang", "gu-Gujr": "નંગ", "hi": "पीस", "en": "pieces"},
}


def say(key: str, language: str | None, **values) -> str:
    """One template, filled. Unknown forms fall back to romanized Gujarati, the shop default."""
    text = T[key][form(language)].format(**values)
    return text[:1].upper() + text[1:] if text[:1].isascii() else text


def _who_prefix(name: str | None, lang: str, aliases: Iterable[str] = ()) -> str:
    if not name:
        return ""
    who = address(name, lang, aliases)
    return {"gu-Latn": f"{who} ne ", "gu-Gujr": f"{who}ને ", "hi": f"{who} को ", "en": f"{who}: "}[lang]


def _mode(mode: str | None, lang: str) -> str:
    return _MODE.get(mode or "", {}).get(lang, "")


def line_text(line: DraftLine, lang: str) -> str:
    amount = money(line.amount_paise)
    if line.kind == "payment":
        return say("line.payment", lang, amount=amount, mode=_mode(line.mode, lang))
    product = product_word(line.product_id, lang)
    qty = qty_unit(line.qty or 0, line.unit, lang)
    return say(f"line.{line.kind}", lang, qty=qty, product=product, amount=amount, mode=_mode(line.mode, lang))


def confirm(draft: Draft, low_stock: tuple[int, str] | None = None, aliases: Iterable[str] = ()) -> str:
    """The read-back of a full draft, e.g. the done test of B2.4:

    "Ramesh bhai, ₹450 cash jama, 2 peti tel udhaar, ₹3,700. Baaki ₹4,500 thase. Sahi chhe?"
    """
    lang = form(draft.language)
    parts = [line_text(line, lang) for line in draft.lines]
    head = ", ".join(([address(draft.customer.name, lang, aliases)] if draft.customer else []) + parts)
    if low_stock:
        qty, unit = low_stock  # the stock before the sale, in the line's unit
        unit_word = qty_unit(qty, unit, lang).split(" ", 1)[1] if unit else ""
        tail = say("confirm.low_stock", lang, qty=qty, unit=unit_word)
    elif draft.customer is not None and draft.balance_after_paise is not None:
        if draft.balance_after_paise < 0:
            tail = say("confirm.advance", lang, balance=money(-draft.balance_after_paise))
        else:
            tail = say("confirm.balance", lang, balance=money(draft.balance_after_paise))
    else:
        tail = say("confirm.plain", lang)
    return f"{head}. {tail}"


def ask(field: str, language: str | None, *, customer: str | None = None, product: str | None = None,
        unit: str | None = None, base_unit: str | None = None, amount_paise: int | None = None,
        alt_paise: int | None = None, customer_aliases: Iterable[str] = ()) -> str:
    """One question for one field (dialog check 4 and 7)."""
    lang = form(language)
    if field == "customer":
        return say("ask.customer", lang)
    if field == "amount":
        return say("ask.amount", lang, who=_who_prefix(customer, lang, customer_aliases))
    if field == "items":
        return say("ask.items", lang, who=_who_prefix(customer, lang, customer_aliases))
    if field.startswith("pack_size"):
        base = _BASE.get(base_unit or "", {}).get(lang, base_unit or "")
        unit_word = UNIT_WORDS.get(unit or "", {}).get(lang, unit or "")
        return say("ask.pack_size", lang, unit=unit_word, product=product or "", base=base)
    if field.startswith("price:"):
        return say("ask.price", lang, product=product or "")
    if field.endswith(".qty") and field.startswith("items["):
        return say("ask.qty", lang, product=product or "")
    if field == "payment.amount_paise" and amount_paise is not None:
        if alt_paise is not None and alt_paise != amount_paise:
            return say("ask.amount_or", lang, amount=money(amount_paise), alt=money(alt_paise))
        return say("ask.uncertain_amount", lang, amount=money(amount_paise))
    if field.endswith(".qty") and field.startswith("items[") and amount_paise is not None:
        return say("ask.uncertain_qty", lang, product=product or "")
    if field.endswith(".product_id"):
        return say("ask.uncertain_product", lang, product=product or "")
    return say("ask.field", lang)


def choose(names: Iterable[str], language: str | None) -> str:
    lang = form(language)
    return say("choose", lang, options=_OR[lang].join(address(n, lang) for n in names))


_BASE_WORD = {
    "g": {"gu-Latn": "gram", "gu-Gujr": "ગ્રામ", "hi": "ग्राम", "en": "g"},
    "ml": {"gu-Latn": "ml", "gu-Gujr": "મિલી", "hi": "मिली", "en": "ml"},
    "piece": {"gu-Latn": "nang", "gu-Gujr": "નંગ", "hi": "पीस", "en": "pieces"},
}


def stock_qty(base: int, unit: str, per_unit: int | None, base_unit: str, language: str | None) -> str:
    """Base units in the sale unit when exact ("2 peti"), else in the base unit ("2500 gram")."""
    lang = form(language)
    if per_unit and base % per_unit == 0:
        return qty_unit(base // per_unit, unit, lang)
    return f"{base} {_BASE_WORD.get(base_unit, {}).get(lang, base_unit)}"


def day_answer(summary, language: str | None, focus: str | None = None) -> str:
    """The spoken day summary (B4.1). `summary`: Person A's DaySummary. `focus`: cash | upi | credit."""
    lang = form(language)
    values = {
        "cash": money(summary.cash_paise), "upi": money(summary.upi_paise),
        "given": money(summary.credit_given_paise), "collected": money(summary.credit_collected_paise),
        "count": summary.txn_count,
    }
    key = {"cash": "answer.day_cash", "upi": "answer.day_upi", "credit": "answer.day_credit"}.get(focus or "", "answer.day")
    return say(key, lang, **values)


def sold_answer(rows: list[tuple[str, str]], language: str | None) -> str:
    """rows: (product id, quantity text) of each product sold today."""
    lang = form(language)
    if not rows:
        return say("answer.sold_none", lang)
    return say("answer.sold", lang, items=", ".join(f"{qty} {product_word(pid, lang)}" for pid, qty in rows))


_WHEN = {
    "gu-Latn": ("aaje", "kale", "{n} divas pehla"),
    "gu-Gujr": ("આજે", "ગઈકાલે", "{n} દિવસ પહેલાં"),
    "hi": ("आज", "कल", "{n} दिन पहले"),
    "en": ("today", "yesterday", "{n} days ago"),
}


def days_ago(days: int, language: str | None) -> str:
    today, yesterday, older = _WHEN[form(language)]
    return today if days <= 0 else yesterday if days == 1 else older.format(n=days)


def advice_answer(language: str | None, name: str | None = None, balance_paise: int | None = None,
                  aliases: Iterable[str] = (), paid_days_ago: int | None = None, paid_paise: int | None = None) -> str:
    """ "Aa nirnay tamaro chhe. Ramesh bhai nu baaki ₹4,500 chhe. Chhelli payment 3 divas pehla, ₹1,000." """
    lang = form(language)
    parts = [say("advice.refuse", lang)]
    if name is None or balance_paise is None:
        parts.append(say("advice.no_customer", lang))
        return " ".join(parts)
    parts.append(balance_answer(name, balance_paise, lang, aliases))
    if paid_days_ago is None or paid_paise is None:
        parts.append(say("advice.no_payment", lang))
    else:
        parts.append(say("advice.last_payment", lang, when=days_ago(paid_days_ago, lang), amount=money(paid_paise)))
    return " ".join(parts)


def balance_answer(name: str, balance_paise: int, language: str | None, aliases: Iterable[str] = ()) -> str:
    lang = form(language)
    who = address(name, lang, aliases)
    if balance_paise > 0:
        return say("answer.balance", lang, who=who, balance=money(balance_paise))
    if balance_paise < 0:
        return say("answer.advance", lang, who=who, balance=money(-balance_paise))
    return say("answer.zero", lang, who=who)


def saved(language: str | None, name: str | None = None, balance_paise: int | None = None,
          aliases: Iterable[str] = ()) -> str:
    """Read from the stored result, never from the draft (PLAN.md section 7)."""
    lang = form(language)
    if name is None or balance_paise is None:
        return say("saved", lang)
    who = address(name, lang, aliases)
    if balance_paise < 0:
        return say("saved.advance", lang, who=who, balance=money(-balance_paise))
    return say("saved.balance", lang, who=who, balance=money(balance_paise))
