import { useEffect, useState } from 'react'
import { getSummaryToday, isAbort } from '../api/client'
import type { DayStockChange } from '../api/types'
import LowStockBadge from '../components/LowStockBadge'
import Page from '../components/Page'
import { qtyFromBase } from '../format'
import { useProducts } from '../hooks/useProducts'

export default function Stock() {
  // The page mounts each time the tab opens, so both lists are always fresh.
  const { products, error } = useProducts()
  const [today, setToday] = useState<Record<string, DayStockChange>>({})

  useEffect(() => {
    const ctrl = new AbortController()
    getSummaryToday({ signal: ctrl.signal })
      .then((s) => setToday(Object.fromEntries(s.summary.stock_changes.map((c) => [c.product_id, c]))))
      .catch((e: unknown) => {
        // The day change is extra information. The stock list still shows without it.
        if (!isAbort(e)) setToday({})
      })
    return () => ctrl.abort()
  }, [])

  return (
    <Page title="Stock">
      {error && <p role="alert" className="text-red-700">{error}</p>}
      {!error && !products && <p className="text-stone-500">Loading…</p>}
      {products && (
        <ul className="divide-y divide-stone-200 overflow-hidden rounded-xl border border-stone-200 bg-white">
          {products.map((p) => {
            const change = today[p.id]?.net_base ?? 0
            return (
              <li key={p.id} className="flex min-h-16 items-center justify-between gap-3 px-4 py-3">
                <span className="flex flex-col">
                  <span className="flex items-center gap-2 text-lg font-semibold">
                    {p.name}
                    {p.low && <LowStockBadge />}
                  </span>
                  {change !== 0 && (
                    <span className={`text-sm ${change < 0 ? 'text-stone-600' : 'text-green-700'}`}>
                      Aaje {change > 0 ? '+' : ''}
                      {qtyFromBase(change, p)}
                    </span>
                  )}
                </span>
                <span className={`text-right text-lg font-bold tabular-nums ${p.low ? 'text-red-700' : ''}`}>
                  {qtyFromBase(p.stock_base, p)}
                </span>
              </li>
            )
          })}
        </ul>
      )}
    </Page>
  )
}
