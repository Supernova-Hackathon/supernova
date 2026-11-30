import { useEffect, useState } from 'react'
import { ApiError, getStatement, isAbort } from '../api/client'
import { messageFor } from '../api/messages'
import type { StatementEntry, StatementResponse } from '../api/types'
import { replacedIds, reversedIds, TYPE_LABEL, visibleEntries } from '../components/EntryRow'
import { rupees, when } from '../format'
import { MODE_LABEL } from '../labels'

/**
 * The read-only customer statement at /s/<token> (C4.4). The signed link is the only key: no login.
 * It shows the shop, the customer, the balance and the last 20 entries (the server sends at most 20).
 * With ?print=1 (the Print button on the Khata page) the print dialog opens once the statement loads.
 */
export default function Statement({ token }: { token: string }) {
  const [data, setData] = useState<StatementResponse | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    const ctrl = new AbortController()
    getStatement(token, { signal: ctrl.signal })
      .then(setData)
      .catch((e: unknown) => {
        if (isAbort(e)) return
        // 403: a changed, broken or expired link. 404 has the same meaning for the shopkeeper's customer.
        const dead = e instanceof ApiError && (e.status === 403 || e.status === 404)
        setError(dead ? 'Aa link have chalti nathi. Dukaan pase navi link mango.' : messageFor(e))
      })
    return () => ctrl.abort()
  }, [token])

  useEffect(() => {
    if (data) document.title = `${data.customer_name} · ${data.shop_name}`
    if (data && new URLSearchParams(location.search).get('print') === '1') {
      // Let the page paint first, so the print shows the statement.
      const t = window.setTimeout(() => window.print(), 300)
      return () => window.clearTimeout(t)
    }
  }, [data])

  const undone = reversedIds(data?.entries ?? [])
  const replaced = replacedIds(data?.entries ?? [])

  return (
    <main className="mx-auto flex min-h-dvh w-full max-w-xl flex-col gap-4 bg-white px-4 py-5">
      {error && (
        <p role="alert" className="rounded-xl border-2 border-red-600 bg-red-50 p-3 text-lg text-red-900">
          {error}
        </p>
      )}
      {!error && !data && <p className="text-stone-500">Loading…</p>}
      {data && (
        <>
          <header className="flex flex-col gap-1 border-b border-stone-200 pb-3">
            <p className="text-sm text-stone-500">{data.shop_name}</p>
            <h1 className="text-2xl font-bold">{data.customer_name}</h1>
            <p className="text-2xl">
              {data.balance_paise > 0 && <span className="font-bold text-red-700">Baaki {rupees(data.balance_paise)}</span>}
              {data.balance_paise < 0 && (
                <span className="font-bold text-green-700">Jama {rupees(Math.abs(data.balance_paise))}</span>
              )}
              {data.balance_paise === 0 && <span className="text-stone-600">Hisaab barabar</span>}
            </p>
          </header>

          <button
            type="button"
            onClick={() => window.print()}
            className="btn min-h-12 border-2 border-brand-700 bg-white text-brand-800 print:hidden"
          >
            Print
          </button>

          <h2 className="text-lg font-bold">Chhelli {data.entries.length} entry</h2>
          {data.entries.length === 0 && <p className="text-stone-500">Koi entry nathi.</p>}
          <ol className="flex flex-col gap-2">
            {visibleEntries(data.entries).map((e) => (
              <li key={e.id} className="break-inside-avoid rounded-xl border border-stone-200 p-3">
                <StatementRow entry={e} names={data.product_names} reversed={undone.has(e.id)} replaced={replaced.has(e.id)} />
              </li>
            ))}
          </ol>

          <footer className="mt-auto border-t border-stone-200 pt-3 text-sm text-stone-500">
            Link chale tya sudhi: {when(data.expires_at)} · Hands-Free Khata
          </footer>
        </>
      )}
    </main>
  )
}

/** One entry of the statement. The statement has no original sentence and no internal fields. */
function StatementRow({
  entry,
  names,
  reversed,
  replaced,
}: {
  entry: StatementEntry
  names: Record<string, string>
  reversed: boolean
  replaced: boolean
}) {
  return (
    <div className={`flex flex-col gap-1 ${reversed || replaced ? 'text-stone-400 line-through' : ''}`}>
      <div className="flex items-baseline justify-between gap-2">
        <span className="font-semibold">
          {reversed && <span className="mr-1 rounded bg-stone-200 px-1 text-xs text-stone-600 no-underline">Cancel</span>}
          {replaced && <span className="mr-1 rounded bg-stone-200 px-1 text-xs text-stone-600 no-underline">Badlayu</span>}
          {!reversed && !replaced && entry.replaces_id && (
            <span className="mr-1 rounded bg-brand-100 px-1 text-xs text-brand-800">Sudharelu</span>
          )}
          {TYPE_LABEL[entry.type]}
        </span>
        <time dateTime={entry.ts} className="shrink-0 text-sm text-stone-500">
          {when(entry.ts)}
        </time>
      </div>
      {entry.items.map((it, i) => (
        <p key={i}>
          {it.qty} {it.unit} {names[it.product_id] ?? it.product_id}
          {it.amount_paise !== 0 && ` — ${rupees(it.amount_paise)}`}
        </p>
      ))}
      {entry.cash_paise !== 0 && (
        <p className="text-green-800">
          Malya {rupees(entry.cash_paise)}
          {entry.mode && ` (${MODE_LABEL[entry.mode] ?? entry.mode})`}
        </p>
      )}
      {entry.credit_paise !== 0 && <p className="text-red-800">Udhaar {rupees(entry.credit_paise)}</p>}
    </div>
  )
}
