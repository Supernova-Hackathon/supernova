"""Contracts of Hands-Free Khata. Frozen after task A1.7.

Source: PLAN.md sections 5 and 6, docs/work-orders.md section 5.
Rules:
- Money is integer paise. Quantity is an integer. No float for money or quantity.
- `confidence` (0 to 1, or null) is the only float in a contract.
- A change to this file after the freeze needs all three persons.
- Extended for editing: `Entry.replaces_id` / `replaced_by`, `Draft.replaces_id`, the
  `stock_adjust` entry type and `adjust` item kind, and `CustomerUpdate`, `StockSet`, `EntryRef`.
"""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StrictInt

# ---------------------------------------------------------------------------
# Value types — work-orders section 5.2
# ---------------------------------------------------------------------------

Paise = Annotated[StrictInt, Field(description="Money in integer paise. 45000 is ₹450.")]
Qty = Annotated[StrictInt, Field(ge=0, description="Integer quantity in the unit that the line names.")]
BaseUnits = Annotated[StrictInt, Field(description="Integer grams, ml or pieces.")]
# A product price: integer paise like every amount (no float), never negative, at most ₹1 crore.
Price = Annotated[
    StrictInt, Field(ge=0, le=1_000_000_000, description="Price in integer paise of one sale unit. 185000 is ₹1,850.")
]
Confidence = Annotated[float | None, Field(ge=0, le=1, description="0 to 1, or null.")]

CustomerId = Annotated[str, Field(pattern=r"^c_[a-z0-9_]+$")]
ProductId = Annotated[str, Field(pattern=r"^p_[a-z0-9_]+$")]

Mode = Literal["cash", "upi"]
Intent = Literal[
    "payment",
    "credit_sale",
    "cash_sale",
    "mixed",
    "restock",
    "query_balance",
    "query_day",
    "query_stock",
]
Language = Literal["gu-Gujr", "gu-Latn", "hi", "en"]
Parser = Literal["rules", "openai"]
SttProvider = Literal["openai", "browser", "typed"]
Source = Literal["voice", "typed"]
BaseUnit = Literal["g", "ml", "piece"]
LineKind = Literal["payment", "credit_sale", "cash_sale", "restock"]
# An entry item can also be `adjust`: a stock count set by hand (`stock_adjust` entry). Not a draft line kind.
EntryItemKind = Literal["payment", "credit_sale", "cash_sale", "restock", "adjust"]
EntryType = Literal["payment", "credit_sale", "cash_sale", "mixed", "restock", "reversal", "stock_adjust"]
Action = Literal[
    "repeat",
    "ask",
    "choose",
    "new_customer",
    "confirm",
    "saved",
    "answer",
    "open_field_for_typing",
    "cancelled",
    "undone",
]
TranscribeReason = Literal["key_not_set", "timeout", "provider_error", "audio_too_large"]
KeyState = Literal["key set", "key not set"]


class Contract(BaseModel):
    """Base model. Unknown fields are refused on every contract."""

    model_config = ConfigDict(extra="forbid")


# ---------------------------------------------------------------------------
# Extraction — PLAN.md section 6.1. Both parsers return exactly this.
# ---------------------------------------------------------------------------


class ExtractedCustomer(Contract):
    text: str
    match_id: CustomerId | None = None
    candidates: list[CustomerId] = Field(default_factory=list)
    confidence: Confidence = None


class ExtractedPayment(Contract):
    amount_paise: Paise | None = None
    mode: Mode | None = None
    confidence: Confidence = None


class ExtractedItem(Contract):
    text: str
    product_id: ProductId | None = None
    qty: Qty | None = None
    unit: str | None = None
    confidence: Confidence = None


class ExtractionResult(Contract):
    intent: Intent | None
    customer: ExtractedCustomer | None = None
    payment: ExtractedPayment | None = None
    items: list[ExtractedItem] = Field(default_factory=list)
    stated_total_paise: Paise | None = None
    missing: list[str] = Field(default_factory=list)
    uncertain: list[str] = Field(default_factory=list)
    language: Language
    parser: Parser


# ---------------------------------------------------------------------------
# Draft — PLAN.md section 6.2. This is what the confirm card shows.
# ---------------------------------------------------------------------------


class DraftCustomer(Contract):
    id: CustomerId
    name: str
    balance_before_paise: Paise


class DraftLine(Contract):
    kind: LineKind
    amount_paise: Paise
    mode: Mode | None = None
    product_id: ProductId | None = None
    qty: Qty | None = None
    unit: str | None = None
    rate_paise: Paise | None = None


class StockChange(Contract):
    product_id: ProductId
    before: StrictInt
    after: StrictInt
    unit: str


class Draft(Contract):
    draft_id: str
    intent: Intent
    customer: DraftCustomer | None = None
    lines: list[DraftLine] = Field(default_factory=list)
    balance_after_paise: Paise | None = None
    stock_changes: list[StockChange] = Field(default_factory=list)
    missing: list[str] = Field(default_factory=list)
    uncertain: list[str] = Field(default_factory=list)
    raw_text: str
    stt_provider: SttProvider
    say: str
    parser: Parser
    language: Language | None = None
    corrected: bool = False
    replaces_id: str | None = Field(
        default=None, description="Set when this draft edits a saved entry: the id of that entry."
    )


# ---------------------------------------------------------------------------
# Stored items — PLAN.md section 5
# ---------------------------------------------------------------------------


class Customer(Contract):
    id: CustomerId
    name: str
    aliases: list[str] = Field(default_factory=list)
    phone: str | None = None
    balance_paise: Paise
    version: StrictInt = 0


class Product(Contract):
    id: ProductId
    name: str
    aliases: list[str] = Field(default_factory=list)
    unit: str = Field(description="The sale unit. price_paise is for one of this unit.")
    base_unit: BaseUnit
    pack_units: dict[str, BaseUnits] = Field(
        default_factory=dict, description="Base units in one of each unit word, e.g. {'peti': 15000}."
    )
    price_paise: Price | None = Field(
        default=None, description="Price of one sale unit. Null for an old record with no price: it cannot be sold until one is set."
    )
    stock_base: BaseUnits
    low_stock_at: BaseUnits
    low: bool = False
    version: StrictInt = 0


class EntryItem(Contract):
    """One product line of an entry. For `adjust` (a stock count set by hand): `qty` is the new count
    in `unit`, `base_qty` is the signed change of the stock in base units, rate and amount are 0."""

    kind: EntryItemKind
    product_id: ProductId
    qty: Qty
    unit: str
    base_qty: BaseUnits
    rate_paise: Paise
    amount_paise: Paise


class Entry(Contract):
    """One ledger entry. `cash_paise` is the money received, in the mode that `mode` names."""

    id: str
    ts: AwareDatetime
    type: EntryType
    customer_id: CustomerId | None = None
    items: list[EntryItem] = Field(default_factory=list)
    cash_paise: Paise = 0
    credit_paise: Paise = 0
    mode: Mode | None = None
    raw_text: str
    language: Language
    confirm_text: str
    source: Source
    stt_provider: SttProvider
    parser: Parser
    corrected: bool = False
    hash: str
    reverses_id: str | None = None
    replaces_id: str | None = Field(default=None, description="On a corrected copy: the id of the entry it replaces.")
    replaced_by: str | None = Field(
        default=None,
        description="Set when the entry was undone or edited: the id of the reversal entry that cancels it.",
    )


class DayTotals(Contract):
    date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    cash_paise: Paise = 0
    upi_paise: Paise = 0
    credit_given_paise: Paise = 0
    credit_collected_paise: Paise = 0
    txn_count: StrictInt = 0
    corrections: StrictInt = 0


# ---------------------------------------------------------------------------
# API shapes — work-orders sections 5.3 to 5.5
# ---------------------------------------------------------------------------


class ErrorDetail(Contract):
    code: str
    message: str


class ErrorBody(Contract):
    error: ErrorDetail


class TranscribeResponse(Contract):
    text: str | None = None
    language: str | None = None
    confidence: Confidence = None
    low_confidence_tokens: list[str] = Field(default_factory=list)
    provider: Literal["openai", "browser"]
    use_browser: bool
    reason: TranscribeReason | None = None


class TurnRequest(Contract):
    text: str
    language_hint: str | None = None
    source: Source = "typed"
    stt_provider: SttProvider = "typed"
    stt_confidence: Confidence = None
    low_confidence_tokens: list[str] = Field(default_factory=list)
    draft_id: str | None = None


class Candidate(Contract):
    id: str
    name: str


class TurnResponse(Contract):
    action: Action
    language: Language
    say: str
    draft: Draft | None = None
    ask_field: str | None = None
    candidates: list[Candidate] = Field(default_factory=list)
    answer: dict[str, Any] | None = None
    entry: Entry | None = None
    error: ErrorDetail | None = None


class CommitRequest(Contract):
    draft_id: str
    confirm_text: str
    source: Source = "typed"


class EntryRef(Contract):
    """Points at a saved entry. `ts` is the entry's own `ts`, exactly as the API returned it."""

    ts: str = Field(min_length=1)


class CustomerUpdate(Contract):
    """PATCH /api/customers/{id}. A field left out stays as it is; `phone: null` or "" clears it."""

    name: str | None = Field(default=None, min_length=1, max_length=80)
    phone: str | None = Field(default=None, max_length=20, pattern=r"^[0-9+\-\s()]*$")


class StockSet(Contract):
    """PUT /api/products/{id}/stock. The new stock count in `unit` (default: the product's sale unit)."""

    qty: Qty
    unit: str | None = None


class ProductUpdate(Contract):
    """PATCH /api/products/{id}. Changes the price only: the stock count has its own route (StockSet)."""

    price_paise: Price


class ProductCreate(Contract):
    """POST /api/products. A new product with its price and its opening stock in `unit`."""

    name: str = Field(min_length=1, max_length=80)
    unit: str = Field(min_length=1, max_length=20, pattern=r"^[^\d\s]+$", description="The sale unit, e.g. packet or kg.")
    price_paise: Price
    qty: Qty = Field(default=0, description="The opening stock, in `unit`.")


class CapabilityStatus(Contract):
    active: str = Field(description="The active provider: openai, browser or rules.")
    chain: list[str]
    openai: KeyState


class StatusResponse(Contract):
    stt: CapabilityStatus
    llm: CapabilityStatus
    tts: CapabilityStatus
    openai_key: KeyState
    storage: Literal["dynamodb-local"] = "dynamodb-local"


ALL_MODELS: tuple[type[BaseModel], ...] = (
    ExtractionResult,
    Draft,
    DraftLine,
    Entry,
    Customer,
    Product,
    DayTotals,
    TurnRequest,
    TurnResponse,
    TranscribeResponse,
    StatusResponse,
    CommitRequest,
    ErrorBody,
    EntryRef,
    CustomerUpdate,
    StockSet,
    ProductUpdate,
    ProductCreate,
)
