import { useEffect, useState } from 'react'
import { getSummaryToday, isAbort } from '../api/client'
import type { DayStockChange, Product } from '../api/types'
import Icon from '../components/Icon'
import LowStockBadge from '../components/LowStockBadge'
import Page from '../components/Page'
import ProductAddSheet from '../components/ProductAddSheet'
import StockEditSheet from '../components/StockEditSheet'
import { useToast } from '../components/Toast'
import { qtyFromBase, rupees } from '../format'
import { useProducts } from '../hooks/useProducts'

export default function Stock() {
  // The page mounts each time the tab opens, so both lists are always fresh.
  const { products, error, reload } = useProducts()
  const [today, setToday] = useState<Record<string, DayStockChange>>({})
  const [query, setQuery] = useState('')
  const [editing, setEditing] = useState<Product | null>(null)
  const [adding, setAdding] = useState(false)
  const [tick, setTick] = useState(0)
  const { show, toast } = useToast()

  useEffect(() => {
    const ctrl = new AbortController()
    getSummaryToday({ signal: ctrl.signal })
      .then((s) => setToday(Object.fromEntries(s.summary.stock_changes.map((c) => [c.product_id, c]))))
      .catch((e: unknown) => {
        // The day change is extra information. The stock list still shows without it.
        if (!isAbort(e)) setToday({})
      })
    return () => ctrl.abort()
  }, [tick])

  const q = query.trim().toLowerCase()
  const matches = (p: Product) => !q || p.name.toLowerCase().includes(q) || p.aliases.some((a) => a.toLowerCase().includes(q))
  // Low stock first, so it is seen without scrolling.
  const shown = (products ?? []).filter(matches).sort((a, b) => Number(b.low) - Number(a.low))
  const lowCount = (products ?? []).filter((p) => p.low).length

  return (
    <Page title="Stock" subtitle={lowCount ? `${lowCount} ${lowCount === 1 ? 'item' : 'items'} running low` : 'All stock OK'}>
      {error && <p role="alert" className="text-red-700">{error}</p>}
      {!error && !products && <p className="text-stone-500">Loading…</p>}
      {products && (
        <button type="button" onClick={() => setAdding(true)} className="btn-secondary min-h-12 self-start">
          <Icon name="plus" className="size-5" />
          Add new item
        </button>
      )}
      {products && products.length > 6 && (
        <label className="relative block">
          <span className="sr-only">Search items</span>
          <Icon name="search" className="pointer-events-none absolute left-4 top-1/2 size-5 -translate-y-1/2 text-stone-400" />
          <input type="search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search items…" className="field pl-11" />
        </label>
      )}
      {products && (
        <ul className="card divide-y divide-stone-100 overflow-hidden">
          {shown.map((p) => {
            const change = today[p.id]?.net_base ?? 0
            return (
              <li key={p.id} className={`flex min-h-[4.5rem] items-center gap-3 px-4 py-3 ${p.low ? 'bg-red-50/60' : ''}`}>
                <span
                  aria-hidden="true"
                  className={`flex size-11 shrink-0 items-center justify-center rounded-xl ${p.low ? 'bg-red-100 text-red-700' : 'bg-brand-50 text-brand-700'}`}
                >
                  <Icon name={p.low ? 'alert' : 'box'} className="size-5" />
                </span>
                <span className="flex min-w-0 flex-1 flex-col">
                  <span className="flex flex-wrap items-center gap-2 text-lg font-bold">
                    {p.name}
                    {p.low && <LowStockBadge />}
                  </span>
                  {/* The price of one sale unit. An old record with no price says so. */}
                  {p.price_paise === null ? (
                    <span className="text-base font-semibold text-amber-800">No price — tap ✎ to add</span>
                  ) : (
                    <span className="text-base text-stone-600 tabular-nums">
                      {rupees(p.price_paise)} / {p.unit}
                    </span>
                  )}
                  {change !== 0 && (
                    <span className={`text-sm font-semibold ${change < 0 ? 'text-stone-600' : 'text-green-700'}`}>
                      Today {change > 0 ? '+' : ''}
                      {qtyFromBase(change, p)}
                    </span>
                  )}
                </span>
                <span className={`text-right text-lg font-extrabold tabular-nums ${p.low ? 'text-red-700' : ''}`}>
                  {qtyFromBase(p.stock_base, p)}
                </span>
                <button
                  type="button"
                  onClick={() => setEditing(p)}
                  aria-label={`Edit price and stock of ${p.name}`}
                  className="icon-btn size-11 text-brand-800"
                >
                  <Icon name="edit" className="size-5" />
                </button>
              </li>
            )
          })}
          {shown.length === 0 && <li className="p-4 text-stone-500">No item named "{query}".</li>}
        </ul>
      )}
      {products && (
        <p className="flex items-start gap-2 text-base text-stone-500">
          <Icon name="mic" className="mt-0.5 size-5 shrink-0" />
          When goods arrive, say "10 kilo sugar arrived". After counting, set the real stock with ✎.
        </p>
      )}
      {editing && (
        <StockEditSheet
          product={editing}
          onClose={() => setEditing(null)}
          onSaved={() => {
            setEditing(null)
            reload()
            setTick((t) => t + 1)
            show('Stock updated.')
          }}
          onPriceSaved={(updated) => {
            // Keep the sheet open on the saved product, so the stock can still be set from it.
            setEditing(updated)
            reload()
            show(updated.price_paise === null ? 'Price saved.' : `Price set to ${rupees(updated.price_paise)} / ${updated.unit}.`)
          }}
        />
      )}
      {adding && (
        <ProductAddSheet
          onClose={() => setAdding(false)}
          onSaved={(created) => {
            setAdding(false)
            reload()
            setTick((t) => t + 1)
            show(`${created.name} added.`)
          }}
        />
      )}
      {toast}
    </Page>
  )
}
