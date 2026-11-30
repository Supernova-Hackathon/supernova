import { useEffect, useState } from 'react'
import { getCustomers, isAbort } from '../api/client'
import type { Entry } from '../api/types'
import DayActions from '../components/DayActions'
import DayTiles from '../components/DayTiles'
import EditEntrySheet from '../components/EditEntrySheet'
import EntryRow, { canEdit, replacedIds, reversedIds, visibleEntries } from '../components/EntryRow'
import Icon from '../components/Icon'
import Page from '../components/Page'
import { useToast } from '../components/Toast'
import { useDaySummary } from '../hooks/useDaySummary'
import { useProducts } from '../hooks/useProducts'

type Filter = 'all' | 'jama' | 'udhaar' | 'vechan' | 'maal'

const FILTERS: { id: Filter; label: string; types: Entry['type'][] }[] = [
  { id: 'all', label: 'All', types: [] },
  { id: 'jama', label: 'Payments', types: ['payment', 'mixed'] },
  { id: 'udhaar', label: 'Credit', types: ['credit_sale', 'mixed'] },
  { id: 'vechan', label: 'Sales', types: ['cash_sale'] },
  { id: 'maal', label: 'Stock in', types: ['restock', 'stock_adjust'] },
]

/** Today: the totals and each entry of the day, newest first (C4.3). Every entry can be corrected. */
export default function Aaj() {
  const { data, error, reload } = useDaySummary()
  const { byId: products, reload: reloadProducts } = useProducts()
  const [names, setNames] = useState<Record<string, string>>({})
  const [filter, setFilter] = useState<Filter>('all')
  const [editing, setEditing] = useState<Entry | null>(null)
  const { show, toast } = useToast()
  const [namesTick, setNamesTick] = useState(0)

  useEffect(() => {
    const ctrl = new AbortController()
    getCustomers({ signal: ctrl.signal })
      .then((cs) => setNames(Object.fromEntries(cs.map((c) => [c.id, c.name]))))
      .catch((e: unknown) => {
        // The names are extra information: the entries still show without them.
        if (!isAbort(e)) setNames({})
      })
    return () => ctrl.abort()
  }, [namesTick])

  const all = data?.entries ?? []
  const undone = reversedIds(all)
  const replaced = replacedIds(all)
  const types = FILTERS.find((f) => f.id === filter)!.types
  const shown = visibleEntries(all).filter((e) => !types.length || types.includes(e.type))

  return (
    <Page
      title="Today's accounts"
      subtitle={data?.summary.date}
      actions={<DayActions summary={data?.summary ?? null} />}
    >
      {error && <p role="alert" className="text-red-700">{error}</p>}
      {!error && !data && <p className="text-stone-500">Loading…</p>}
      {data && (
        <>
          <DayTiles summary={data.summary} />

          <h2 className="mt-2 text-xl font-extrabold">Today's entries</h2>
          <div role="group" aria-label="Filter" className="no-scrollbar -mx-4 flex gap-2 overflow-x-auto px-4 print:hidden">
            {FILTERS.map((f) => (
              <button
                key={f.id}
                type="button"
                aria-pressed={filter === f.id}
                onClick={() => setFilter(f.id)}
                className={`shrink-0 ${filter === f.id ? 'chip-on' : 'chip-off'}`}
              >
                {f.label}
              </button>
            ))}
          </div>

          {shown.length === 0 && (
            <div className="card flex flex-col items-center gap-2 p-6 text-center text-stone-500">
              <Icon name="mic" className="size-8 text-brand-600" />
              <p>{all.length === 0 ? 'No entries today yet. Go to the Speak tab to add one.' : 'No entries of this type.'}</p>
            </div>
          )}
          {/* The server sends the entries of the day newest first. An undone or replaced entry is struck
              through: the Entries tile does not count it. */}
          <ol className="flex flex-col gap-2">
            {shown.map((e) => {
              const cancelled = undone.has(e.id)
              return (
                <li key={e.id} className="card break-inside-avoid p-3">
                  <EntryRow
                    entry={e}
                    products={products}
                    customerName={e.customer_id ? (names[e.customer_id] ?? e.customer_id) : undefined}
                    reversed={cancelled}
                    replaced={replaced.has(e.id)}
                    onEdit={canEdit(e, cancelled || replaced.has(e.id)) ? () => setEditing(e) : undefined}
                  />
                </li>
              )
            })}
          </ol>
        </>
      )}
      {editing && (
        <EditEntrySheet
          entry={editing}
          products={products}
          onClose={() => setEditing(null)}
          onSaved={() => {
            setEditing(null)
            reload()
            reloadProducts()
            setNamesTick((t) => t + 1)
            show('Entry updated.')
          }}
        />
      )}
      {toast}
    </Page>
  )
}
