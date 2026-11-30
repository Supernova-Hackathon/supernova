// One function for each endpoint of work orders section 5.3.
// nginx (port 8080) or the Vite dev proxy sends /api to FastAPI. No key is ever sent or read here.

import type {
  AdminLog,
  CommitRequest,
  CommitResult,
  Customer,
  CustomerUpdate,
  EditRequest,
  Entry,
  ErrorBody,
  Product,
  ProductCreate,
  ProductUpdate,
  ShareResponse,
  StatementResponse,
  StatusResponse,
  StockSet,
  SummaryResponse,
  TranscribeResponse,
  TurnRequest,
  TurnResponse,
  UndoRequest,
} from './types'

/**
 * A failed call. `code` is the server error code (duplicate, conflict, not_found, ...), or one of:
 * - `network`: the server did not answer.
 * - `not_available`: the route does not exist yet (HTTP 404 with no domain error).
 * - `bad_response`: the answer was not the expected JSON.
 */
export class ApiError extends Error {
  readonly code: string
  readonly status: number

  constructor(code: string, message: string, status = 0) {
    super(message)
    this.name = 'ApiError'
    this.code = code
    this.status = status
  }
}

/** True if `e` is the abort of a request that the page cancelled. Ignore these. */
export function isAbort(e: unknown): boolean {
  return e instanceof DOMException && e.name === 'AbortError'
}

type Options = { signal?: AbortSignal }

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  let res: Response
  try {
    res = await fetch(`/api${path}`, { ...init, headers: { Accept: 'application/json', ...init.headers } })
  } catch (e) {
    if (isAbort(e)) throw e
    throw new ApiError('network', 'The server did not answer.')
  }

  let body: unknown = null
  try {
    body = await res.json()
  } catch {
    // A body that is not JSON. nginx sends HTML for a 502 while the backend starts.
  }

  if (!res.ok) {
    const err = (body as ErrorBody | null)?.error
    if (res.status === 404 && (!err || err.message === 'Not Found')) {
      throw new ApiError('not_available', `${path} is not available yet.`, 404)
    }
    if (err?.code) throw new ApiError(err.code, err.message, res.status)
    throw new ApiError(res.status >= 500 ? 'network' : 'bad_response', `HTTP ${res.status}`, res.status)
  }
  if (body === null) throw new ApiError('bad_response', 'The answer was not JSON.', res.status)
  return body as T
}

const get = <T>(path: string, o: Options = {}) => request<T>(path, { signal: o.signal })

const send = <T>(method: string, path: string, json?: unknown, o: Options = {}) =>
  request<T>(path, {
    method,
    signal: o.signal,
    ...(json === undefined ? {} : { headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(json) }),
  })

const post = <T>(path: string, json?: unknown, o: Options = {}) => send<T>('POST', path, json, o)

// --- System -----------------------------------------------------------------

export const getHealth = (o?: Options) => get<{ ok: boolean }>('/health', o)
export const getStatus = (o?: Options) => get<StatusResponse>('/status', o)
export const getAdminLog = (o?: Options) => get<AdminLog>('/admin/log', o)

// --- Speech and turns -------------------------------------------------------

/** Send recorded audio as multipart/form-data (work orders section 5.4). */
export function transcribe(audio: Blob, languageHint?: string, durationMs?: number, o: Options = {}) {
  const form = new FormData()
  const ext = audio.type.includes('ogg') ? 'ogg' : audio.type.includes('mp4') ? 'mp4' : 'webm'
  form.append('audio', audio, `audio.${ext}`)
  if (languageHint) form.append('language_hint', languageHint)
  if (durationMs !== undefined) form.append('duration_ms', String(Math.round(durationMs)))
  // No Content-Type header: the browser sets the multipart boundary.
  return request<TranscribeResponse>('/transcribe', { method: 'POST', body: form, signal: o.signal })
}

export const turn = (body: TurnRequest, o?: Options) => post<TurnResponse>('/turn', body, o)

/** Change one field of a draft (B3.2): a tap on the confirm card. */
export const editDraft = (draftId: string, body: EditRequest, o?: Options) =>
  post<TurnResponse>(`/drafts/${encodeURIComponent(draftId)}/edit`, body, o)

// --- Ledger -----------------------------------------------------------------

export const commit = (body: CommitRequest, o?: Options) => post<CommitResult>('/commit', body, o)
export const undo = (body: UndoRequest = {}, o?: Options) => post<CommitResult>('/undo', body, o)

export const getCustomers = (o?: Options) => get<Customer[]>('/customers', o)
export const getCustomerEntries = (customerId: string, o?: Options) =>
  get<Entry[]>(`/customers/${encodeURIComponent(customerId)}/entries`, o)
export const getProducts = (o?: Options) => get<Product[]>('/products', o)
export const getSummaryToday = (o?: Options) => get<SummaryResponse>('/summary/today', o)

// --- Editing saved records --------------------------------------------------

/**
 * A draft that corrects a saved entry: the confirm card opens with the entry's values. Saving it (POST
 * /api/commit) cancels the old entry and stores the corrected copy in one write. `ts` locates the entry.
 */
export const entryDraft = (entry: Pick<Entry, 'id' | 'ts'>, o?: Options) =>
  post<TurnResponse>(`/entries/${encodeURIComponent(entry.id)}/draft`, { ts: entry.ts }, o)

/** Change a customer's name or phone. The old name stays as an alias, so voice still finds them. */
export const updateCustomer = (customerId: string, body: CustomerUpdate, o?: Options) =>
  send<Customer>('PATCH', `/customers/${encodeURIComponent(customerId)}`, body, o)

/** Change a product's price (one sale unit). The stock count does not change. */
export const updateProduct = (productId: string, body: ProductUpdate, o?: Options) =>
  send<Product>('PATCH', `/products/${encodeURIComponent(productId)}`, body, o)

/** Add a product with its price and opening stock. The opening stock is saved as a "Stock set" entry. */
export const createProduct = (body: ProductCreate, o?: Options) => post<Product>('/products', body, o)

/** Set a product's stock count. The server stores the difference as a stock_adjust entry. */
export const setStock = (productId: string, body: StockSet, o?: Options) =>
  send<CommitResult>('PUT', `/products/${encodeURIComponent(productId)}/stock`, body, o)

// --- Sharing ----------------------------------------------------------------

export const share = (customerId: string, o?: Options) =>
  post<ShareResponse>(`/share/${encodeURIComponent(customerId)}`, undefined, o)
export const getStatement = (token: string, o?: Options) =>
  get<StatementResponse>(`/s/${encodeURIComponent(token)}`, o)
