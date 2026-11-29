import { useEffect, useState } from 'react'
import { getCustomerEntries, getCustomers, isAbort } from '../api/client'
import { messageFor } from '../api/messages'
import type { Customer, Entry, Product } from '../api/types'
import Page from '../components/Page'
import { rupees, when } from '../format'
import { productWord, useProducts } from '../hooks/useProducts'
import { MODE_LABEL } from '../labels'

/** "Baaki ₹4,500" (the customer owes), "Jama ₹200" (advance) or "Hisaab barabar" (zero). */
function BalanceText({ paise }: { paise: number }) {
  if (paise > 0) return <span className="font-bold text-red-700">Baaki {rupees(paise)}</span>
  if (paise < 0) return <span className="font-bold text-green-700">Jama {rupees(Math.abs(paise))}</span>
  return <span className="text-stone-500">Hisaab barabar</span>
}

export default function Khata() {
  const [customers, setCustomers] = useState<Customer[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [open, setOpen] = useState<Customer | null>(null)
  const { byId: products } = useProducts()

  // The page mounts each time the tab opens, so the list is always fresh.
  useEffect(() => {
    const ctrl = new AbortController()
    getCustomers({ signal: ctrl.signal })
      .then(setCustomers) // The server sorts by the highest balance first.
      .catch((e: unknown) => {
        if (!isAbort(e)) setError(messageFor(e))
      })
    return () => ctrl.abort()
  }, [])

  if (open) return <History customer={open} products={products} onBack={() => setOpen(null)} />

  return (
    <Page title="Khata">
      {error && <p role="alert" className="text-red-700">{error}</p>}
      {!error && !customers && <p className="text-stone-500">Loading…</p>}
      {customers?.length === 0 && <p className="text-stone-500">Haju koi grahak nathi.</p>}
      {customers && customers.length > 0 && (
        <ul className="divide-y divide-stone-200 overflow-hidden rounded-xl border border-stone-200 bg-white">
          {customers.map((c) => (
            <li key={c.id}>
              <button
                type="button"
                onClick={() => setOpen(c)}
                className="flex min-h-16 w-full items-center justify-between gap-3 px-4 py-3 text-left active:bg-stone-100"
              >
                <span className="text-lg font-semibold">{c.name}</span>
                <span className="text-right text-lg">
                  <BalanceText paise={c.balance_paise} />
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </Page>
  )
}

/** The history of one customer, newest first (the server sorts it). */
function History({
  customer,
  products,
  onBack,
}: {
  customer: Customer
  products: Record<string, Product>
  onBack: () => void
}) {
  const [entries, setEntries] = useState<Entry[] | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    const ctrl = new AbortController()
    getCustomerEntries(customer.id, { signal: ctrl.signal })
      .then(setEntries)
      .catch((e: unknown) => {
        if (!isAbort(e)) setError(messageFor(e))
      })
    return () => ctrl.abort()
  }, [customer.id])

  return (
    <Page title={customer.name}>
      <button type="button" onClick={onBack} className="btn -ml-2 self-start px-2 text-teal-800">
        ← Khata
      </button>
      <p className="text-2xl">
        <BalanceText paise={customer.balance_paise} />
      </p>

      {error && <p role="alert" className="text-red-700">{error}</p>}
      {!error && !entries && <p className="text-stone-500">Loading…</p>}
      {entries?.length === 0 && <p className="text-stone-500">Haju koi entry nathi.</p>}
      {entries && entries.length > 0 && (
        <ol className="flex flex-col gap-2">
          {entries.map((e) => (
            <li key={e.id} className="rounded-xl border border-stone-200 bg-white p-3">
              <EntryRow entry={e} products={products} />
            </li>
          ))}
        </ol>
      )}
    </Page>
  )
}

const TYPE_LABEL: Record<Entry['type'], string> = {
  payment: 'Jama',
  credit_sale: 'Udhaar',
  cash_sale: 'Cash vechan',
  mixed: 'Jama + Udhaar',
  restock: 'Maal aavyo',
  reversal: 'Undo',
}

/** One entry: the date, the type, each item, the money in and the credit, and the original sentence. */
function EntryRow({ entry, products }: { entry: Entry; products: Record<string, Product> }) {
  return (
    <div className="flex flex-col gap-1">
      <div className="flex items-baseline justify-between gap-2">
        <span className="font-semibold">{TYPE_LABEL[entry.type]}</span>
        <time dateTime={entry.ts} className="text-sm text-stone-500">
          {when(entry.ts)}
        </time>
      </div>
      {entry.items.map((it, i) => (
        <p key={i}>
          {it.qty} {it.unit} {productWord(it.product_id, products)} — {rupees(it.amount_paise)}
        </p>
      ))}
      {entry.cash_paise !== 0 && (
        <p className="text-green-800">
          Malya {rupees(entry.cash_paise)}
          {entry.mode && ` (${MODE_LABEL[entry.mode] ?? entry.mode})`}
        </p>
      )}
      {entry.credit_paise !== 0 && <p className="text-red-800">Udhaar {rupees(entry.credit_paise)}</p>}
      {entry.raw_text && <p className="text-sm text-stone-500">“{entry.raw_text}”</p>}
    </div>
  )
}
