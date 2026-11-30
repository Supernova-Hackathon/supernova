// Contract types. They match the JSON schema files in backend/app/contracts/schema/ (A1.1) and the
// route-only response models in backend/app/api/routes/. Work orders section 5.
//
// Money is integer paise (45000 is ₹450). The browser only formats it; it never adds or subtracts it.

/** Money in integer paise. */
export type Paise = number
/** Integer grams, ml or pieces. */
export type BaseUnits = number
/** An ISO 8601 date-time string with a time zone. */
export type DateTime = string

export type KeyState = 'key set' | 'key not set'
export type Mode = 'cash' | 'upi'
export type Intent =
  | 'payment'
  | 'credit_sale'
  | 'cash_sale'
  | 'mixed'
  | 'restock'
  | 'query_balance'
  | 'query_day'
  | 'query_stock'
export type Language = 'gu-Gujr' | 'gu-Latn' | 'hi' | 'en'
export type Parser = 'rules' | 'openai'
export type SttProvider = 'openai' | 'browser' | 'typed'
export type Source = 'voice' | 'typed'
export type BaseUnit = 'g' | 'ml' | 'piece'
export type LineKind = 'payment' | 'credit_sale' | 'cash_sale' | 'restock'
/** An entry item kind: a line kind, or `adjust` (a stock count set by hand; amount 0). */
export type ItemKind = LineKind | 'adjust'
export type EntryType = 'payment' | 'credit_sale' | 'cash_sale' | 'mixed' | 'restock' | 'reversal' | 'stock_adjust'
export type Action =
  | 'repeat'
  | 'ask'
  | 'choose'
  | 'new_customer'
  | 'confirm'
  | 'saved'
  | 'answer'
  | 'open_field_for_typing'
  | 'cancelled'
  | 'undone'
export type TranscribeReason = 'key_not_set' | 'timeout' | 'provider_error' | 'audio_too_large'

// ---------------------------------------------------------------------------
// Draft (PLAN.md section 6.2) — what the confirm card shows
// ---------------------------------------------------------------------------

export type DraftCustomer = {
  id: string
  name: string
  balance_before_paise: Paise
}

export type DraftLine = {
  kind: LineKind
  amount_paise: Paise
  mode?: Mode | null
  product_id?: string | null
  qty?: number | null
  unit?: string | null
  rate_paise?: Paise | null
}

export type StockChange = {
  product_id: string
  before: number
  after: number
  unit: string
}

export type Draft = {
  draft_id: string
  intent: Intent
  customer?: DraftCustomer | null
  lines: DraftLine[]
  balance_after_paise?: Paise | null
  stock_changes: StockChange[]
  missing: string[]
  uncertain: string[]
  raw_text: string
  stt_provider: SttProvider
  say: string
  parser: Parser
  language?: Language | null
  corrected?: boolean
  /** Set when this draft corrects a saved entry: saving it replaces that entry. */
  replaces_id?: string | null
}

// ---------------------------------------------------------------------------
// Stored items (PLAN.md section 5)
// ---------------------------------------------------------------------------

export type Customer = {
  id: string
  name: string
  aliases: string[]
  phone?: string | null
  /** What the customer owes the shop. Negative is an advance. */
  balance_paise: Paise
  version: number
}

export type Product = {
  id: string
  name: string
  aliases: string[]
  /** The sale unit. price_paise is for one of this unit. */
  unit: string
  base_unit: BaseUnit
  /** Base units in one of each unit word, for example {peti: 15000}. */
  pack_units: Record<string, BaseUnits>
  /** The price of one sale unit. Null for an old record with no price: it cannot be sold until one is set. */
  price_paise: Paise | null
  stock_base: BaseUnits
  low_stock_at: BaseUnits
  low: boolean
  version: number
}

export type EntryItem = {
  kind: ItemKind
  product_id: string
  qty: number
  unit: string
  base_qty: BaseUnits
  rate_paise: Paise
  amount_paise: Paise
}

export type Entry = {
  id: string
  ts: DateTime
  type: EntryType
  customer_id?: string | null
  items: EntryItem[]
  /** The money received, in the mode that `mode` names. */
  cash_paise: Paise
  credit_paise: Paise
  mode?: Mode | null
  raw_text: string
  language: Language
  confirm_text: string
  source: Source
  stt_provider: SttProvider
  parser: Parser
  corrected: boolean
  hash: string
  reverses_id?: string | null
  /** On a corrected copy: the id of the entry it replaced. */
  replaces_id?: string | null
  /** Set when a later undo or edit cancelled this entry: the id of the reversing entry. */
  replaced_by?: string | null
}

// ---------------------------------------------------------------------------
// API shapes (work orders sections 5.3 to 5.5)
// ---------------------------------------------------------------------------

export type ErrorDetail = { code: string; message: string }
export type ErrorBody = { error: ErrorDetail }

export type TranscribeResponse = {
  text?: string | null
  language?: string | null
  /** 0 to 1, or null. The only float in a contract. */
  confidence?: number | null
  low_confidence_tokens: string[]
  provider: 'openai' | 'browser'
  use_browser: boolean
  reason?: TranscribeReason | null
}

export type TurnRequest = {
  text: string
  language_hint?: string | null
  source?: Source
  stt_provider?: SttProvider
  stt_confidence?: number | null
  low_confidence_tokens?: string[]
  draft_id?: string | null
}

export type Candidate = { id: string; name: string }

export type TurnResponse = {
  action: Action
  language: Language
  say: string
  draft?: Draft | null
  ask_field?: string | null
  candidates: Candidate[]
  answer?: Record<string, unknown> | null
  entry?: Entry | null
  error?: ErrorDetail | null
}

/** POST /api/drafts/{id}/edit (B3.2). `value` is paise for an amount and a count for a quantity. */
export type EditRequest = {
  /** customer | payment.amount_paise | payment.mode | items[i].qty | items[i].unit | items[i].product_id | pack_size:<product>:<unit> */
  field: string
  value: number | string
}

export type CommitRequest = {
  draft_id: string
  confirm_text: string
  source?: Source
}

/** POST /api/commit and POST /api/undo (api/routes/transactions.py). */
export type CommitResult = {
  entry: Entry
  customer?: Customer | null
  products: Product[]
}

/** PATCH /api/customers/{id}. Only the fields that are sent change. */
export type CustomerUpdate = {
  name?: string
  phone?: string | null
}

/** PUT /api/products/{id}/stock: the new count, in `unit` (default: the product's sale unit). */
export type StockSet = {
  qty: number
  unit?: string
}

/** PATCH /api/products/{id}: the price of one sale unit. The stock count has its own route. */
export type ProductUpdate = {
  price_paise: Paise
}

/** POST /api/products: a new product with its price and its opening stock in `unit`. */
export type ProductCreate = {
  name: string
  unit: string
  price_paise: Paise
  qty?: number
}

export type UndoRequest = {
  confirm_text?: string
  source?: Source
}

export type CapabilityStatus = {
  /** The active provider: openai, browser or rules. */
  active: string
  chain: string[]
  openai: KeyState
}

export type StatusResponse = {
  stt: CapabilityStatus
  llm: CapabilityStatus
  tts: CapabilityStatus
  openai_key: KeyState
  storage: 'dynamodb-local'
}

/** The net stock change of one product in the day, in base units (ledger/totals.py). */
export type DayStockChange = {
  product_id: string
  name: string
  base_unit: string
  sold_base: BaseUnits
  restocked_base: BaseUnits
  /** Stock counts set by hand that day (stock_adjust entries), signed. */
  adjusted_base: BaseUnits
  /** restocked + adjusted − sold. */
  net_base: BaseUnits
}

export type DaySummary = {
  date: string
  cash_paise: Paise
  upi_paise: Paise
  received_paise: Paise
  credit_given_paise: Paise
  credit_collected_paise: Paise
  txn_count: number
  corrections: number
  confirmed_without_correction_pct?: number | null
  stock_changes: DayStockChange[]
  totals_match: boolean
}

/** GET /api/summary/today (api/routes/reports.py). */
export type SummaryResponse = {
  summary: DaySummary
  entries: Entry[]
}

/** POST /api/share/{customer_id} (api/routes/statements.py). */
export type ShareResponse = {
  /** "/s/<token>", the path of the statement page. */
  link: string
  /** The full link that goes into the message. */
  url: string
  text: string
  whatsapp_url: string
  expires_at: DateTime
}

export type StatementEntry = {
  id: string
  ts: DateTime
  type: EntryType
  items: EntryItem[]
  cash_paise: Paise
  credit_paise: Paise
  mode?: Mode | null
  reverses_id?: string | null
  /** On a corrected copy: the id of the entry it replaced. */
  replaces_id?: string | null
  replaced_by?: string | null
}

/** GET /api/s/{token}. */
export type StatementResponse = {
  shop_name: string
  customer_name: string
  balance_paise: Paise
  entries: StatementEntry[]
  product_names: Record<string, string>
  expires_at: DateTime
}

/** GET /api/admin/log (api/routes/system.py). */
export type ProviderCall = {
  at: DateTime
  capability: string
  provider: string
  model?: string | null
  /** ok, client_side or <reason>:<ErrorClass>. */
  result: string
  ms: number
}

export type TurnTimes = {
  at: DateTime
  draft_id: string
  stt_provider?: string | null
  stt_ms?: number | null
  parse_ms?: number | null
  commit_ms?: number | null
}

export type AdminLog = {
  calls: ProviderCall[]
  turns: TurnTimes[]
}
