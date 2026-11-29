import { useEffect, useState } from 'react'
import { getCustomerEntries, getCustomers, isAbort } from '../api/client'
import { messageFor } from '../api/messages'
import type { Customer, Entry, Product } from '../api/types'
import EntryRow, { reversedIds } from '../components/EntryRow'
import Page from '../components/Page'
import SharePanel from '../components/SharePanel'
import { rupees } from '../format'
import { useProducts } from '../hooks/useProducts'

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

  const undone = reversedIds(entries ?? [])

  return (
    <Page title={customer.name}>
      <button type="button" onClick={onBack} className="btn -ml-2 self-start px-2 text-teal-800">
        ← Khata
      </button>
      <p className="text-2xl">
        <BalanceText paise={customer.balance_paise} />
      </p>
      <SharePanel customerId={customer.id} />

      {error && <p role="alert" className="text-red-700">{error}</p>}
      {!error && !entries && <p className="text-stone-500">Loading…</p>}
      {entries?.length === 0 && <p className="text-stone-500">Haju koi entry nathi.</p>}
      {entries && entries.length > 0 && (
        <ol className="flex flex-col gap-2">
          {entries.map((e) => (
            <li key={e.id} className="rounded-xl border border-stone-200 bg-white p-3">
              <EntryRow entry={e} products={products} reversed={undone.has(e.id)} />
            </li>
          ))}
        </ol>
      )}
    </Page>
  )
}
