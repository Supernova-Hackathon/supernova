import { useEffect, useMemo, useState } from 'react'
import { getCustomerEntries, getCustomers, isAbort } from '../api/client'
import { messageFor } from '../api/messages'
import type { Customer, Entry, Product } from '../api/types'
import CustomerEditSheet from '../components/CustomerEditSheet'
import EditEntrySheet from '../components/EditEntrySheet'
import EntryRow, { canEdit, replacedIds, reversedIds, visibleEntries } from '../components/EntryRow'
import Icon from '../components/Icon'
import Page from '../components/Page'
import SharePanel from '../components/SharePanel'
import { useToast } from '../components/Toast'
import { rupees } from '../format'
import { useProducts } from '../hooks/useProducts'

/** "Baaki ₹4,500" (the customer owes), "Jama ₹200" (advance) or "Hisaab barabar" (zero). */
function BalanceText({ paise }: { paise: number }) {
  if (paise > 0) return <span className="font-bold text-red-700">Baaki {rupees(paise)}</span>
  if (paise < 0) return <span className="font-bold text-green-700">Jama {rupees(Math.abs(paise))}</span>
  return <span className="text-stone-500">Hisaab barabar</span>
}

const initials = (name: string) =>
  name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((w) => w[0]!.toUpperCase())
    .join('')

const AVATAR = ['bg-brand-100 text-brand-800', 'bg-saffron-100 text-saffron-800', 'bg-sky-100 text-sky-800', 'bg-violet-100 text-violet-800']
const avatarTone = (id: string) => AVATAR[[...id].reduce((a, c) => a + c.charCodeAt(0), 0) % AVATAR.length]

function Avatar({ customer, big = false }: { customer: Customer; big?: boolean }) {
  return (
    <span
      aria-hidden="true"
      className={`flex shrink-0 items-center justify-center rounded-full font-extrabold ${avatarTone(customer.id)} ${
        big ? 'size-16 text-2xl' : 'size-12 text-lg'
      }`}
    >
      {initials(customer.name) || '?'}
    </span>
  )
}

export default function Khata() {
  const [customers, setCustomers] = useState<Customer[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [openId, setOpenId] = useState<string | null>(null)
  const [query, setQuery] = useState('')
  const [tick, setTick] = useState(0)
  const { byId: products, reload: reloadProducts } = useProducts()

  // The page mounts each time the tab opens, so the list is always fresh. `tick` reloads after an edit.
  useEffect(() => {
    const ctrl = new AbortController()
    getCustomers({ signal: ctrl.signal })
      .then((cs) => {
        setCustomers(cs) // The server sorts by the highest balance first.
        setError(null)
      })
      .catch((e: unknown) => {
        if (!isAbort(e)) setError(messageFor(e))
      })
    return () => ctrl.abort()
  }, [tick])

  const reload = () => {
    setTick((t) => t + 1)
    reloadProducts()
  }

  const open = customers?.find((c) => c.id === openId) ?? null
  const q = query.trim().toLowerCase()
  const shown = useMemo(
    () =>
      (customers ?? []).filter(
        (c) => !q || c.name.toLowerCase().includes(q) || c.aliases.some((a) => a.toLowerCase().includes(q)) || (c.phone ?? '').includes(q),
      ),
    [customers, q],
  )

  if (open) {
    return <History key={open.id} customer={open} products={products} onBack={() => setOpenId(null)} onChanged={reload} />
  }

  // Counts only: the browser never adds money (every total comes from the server).
  const owing = (customers ?? []).filter((c) => c.balance_paise > 0).length
  const clear = (customers ?? []).length - owing

  return (
    <Page title="Khata" subtitle="Grahako nu udhaar">
      {error && <p role="alert" className="text-red-700">{error}</p>}
      {!error && !customers && <p className="text-stone-500">Loading…</p>}
      {customers && customers.length > 0 && (
        <div className="grid grid-cols-2 gap-2">
          <div className="card p-4">
            <p className="text-3xl font-extrabold text-red-700">{owing}</p>
            <p className="text-base text-stone-600">grahak pase baaki</p>
          </div>
          <div className="card p-4">
            <p className="text-3xl font-extrabold text-green-700">{clear}</p>
            <p className="text-base text-stone-600">hisaab barabar / jama</p>
          </div>
        </div>
      )}
      {customers && customers.length > 4 && (
        <label className="relative block">
          <span className="sr-only">Grahak shodho</span>
          <Icon name="search" className="pointer-events-none absolute left-4 top-1/2 size-5 -translate-y-1/2 text-stone-400" />
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Grahak shodho…"
            className="field pl-11"
          />
        </label>
      )}
      {customers?.length === 0 && (
        <div className="card flex flex-col items-center gap-2 p-6 text-center text-stone-500">
          <Icon name="book" className="size-8 text-brand-600" />
          <p>Haju koi grahak nathi. Bolo tab ma pehli entry bolo.</p>
        </div>
      )}
      {customers && customers.length > 0 && (
        <ul className="card divide-y divide-stone-100 overflow-hidden">
          {shown.map((c) => (
            <li key={c.id}>
              <button
                type="button"
                onClick={() => setOpenId(c.id)}
                className="flex min-h-[4.5rem] w-full items-center gap-3 px-4 py-3 text-left transition hover:bg-stone-50 active:bg-stone-100"
              >
                <Avatar customer={c} />
                <span className="min-w-0 flex-1">
                  <span className="block text-lg font-bold leading-snug">{c.name}</span>
                  <span className="block text-base">
                    <BalanceText paise={c.balance_paise} />
                    {c.phone && <span className="text-stone-500"> · {c.phone}</span>}
                  </span>
                </span>
                <Icon name="chevron-right" className="size-5 shrink-0 text-stone-400" />
              </button>
            </li>
          ))}
          {shown.length === 0 && <li className="p-4 text-stone-500">"{query}" naam no koi grahak nathi.</li>}
        </ul>
      )}
    </Page>
  )
}

/** The history of one customer, newest first (the server sorts it). Every entry can be corrected. */
function History({
  customer,
  products,
  onBack,
  onChanged,
}: {
  customer: Customer
  products: Record<string, Product>
  onBack: () => void
  /** Something changed (an entry, the name): reload the customer list. */
  onChanged: () => void
}) {
  const [entries, setEntries] = useState<Entry[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [editing, setEditing] = useState<Entry | null>(null)
  const [editCustomer, setEditCustomer] = useState(false)
  const [tick, setTick] = useState(0)
  const { show, toast } = useToast()

  useEffect(() => {
    const ctrl = new AbortController()
    getCustomerEntries(customer.id, { signal: ctrl.signal })
      .then(setEntries)
      .catch((e: unknown) => {
        if (!isAbort(e)) setError(messageFor(e))
      })
    return () => ctrl.abort()
  }, [customer.id, tick])

  const all = entries ?? []
  const undone = reversedIds(all)
  const replaced = replacedIds(all)
  const shown = visibleEntries(all)

  return (
    <Page title={customer.name} subtitle={customer.phone ?? undefined} onBack={onBack} backLabel="Khata">
      <div className="card flex items-center gap-4 p-4">
        <Avatar customer={customer} big />
        <div className="min-w-0 flex-1">
          <p className="text-base text-stone-600">Hisaab</p>
          <p className="text-3xl">
            <BalanceText paise={customer.balance_paise} />
          </p>
        </div>
      </div>
      <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
        <button type="button" onClick={() => setEditCustomer(true)} className="btn-ghost min-h-12">
          <Icon name="edit" className="size-5" />
          Naam / phone badlo
        </button>
        <SharePanel customerId={customer.id} />
      </div>

      <h2 className="mt-2 text-xl font-extrabold">Entries</h2>
      {error && <p role="alert" className="text-red-700">{error}</p>}
      {!error && !entries && <p className="text-stone-500">Loading…</p>}
      {entries?.length === 0 && <p className="text-stone-500">Haju koi entry nathi.</p>}
      {shown.length > 0 && (
        <ol className="flex flex-col gap-2">
          {shown.map((e) => {
            const cancelled = undone.has(e.id)
            return (
              <li key={e.id} className="card p-3">
                <EntryRow
                  entry={e}
                  products={products}
                  reversed={cancelled}
                  replaced={replaced.has(e.id)}
                  onEdit={canEdit(e, cancelled || replaced.has(e.id)) ? () => setEditing(e) : undefined}
                />
              </li>
            )
          })}
        </ol>
      )}

      {editing && (
        <EditEntrySheet
          entry={editing}
          products={products}
          onClose={() => setEditing(null)}
          onSaved={() => {
            setEditing(null)
            setTick((t) => t + 1)
            onChanged()
            show('Entry badlai gai.')
          }}
        />
      )}
      {editCustomer && (
        <CustomerEditSheet
          customer={customer}
          onClose={() => setEditCustomer(false)}
          onSaved={() => {
            setEditCustomer(false)
            onChanged()
            show('Vigat save thai gai.')
          }}
        />
      )}
      {toast}
    </Page>
  )
}
