import { useState } from 'react'
import type { DayStockChange } from '../api/types'
import AdminLog from '../components/AdminLog'
import DayActions from '../components/DayActions'
import DayTiles from '../components/DayTiles'
import Icon from '../components/Icon'
import Page from '../components/Page'
import SetupStatus from '../components/SetupStatus'
import { qtyFromBase } from '../format'
import { useDaySummary } from '../hooks/useDaySummary'
import { useProducts } from '../hooks/useProducts'

/** The day report: the totals, the stock changes of the day, and the Setup status (C4.3, C1.5). */
export default function Report() {
  const { data, error } = useDaySummary()
  const { byId: products } = useProducts()
  const [setup, setSetup] = useState(false)
  const [details, setDetails] = useState(false)
  const changes = data?.summary.stock_changes ?? []

  /** Base units in the product's sale unit when the product is known, else in the base unit. */
  const qty = (base: number, productId: string, baseUnit: string) =>
    products[productId] ? qtyFromBase(base, products[productId]) : `${base} ${baseUnit}`

  /** A stock correction set by hand on the Stock page (stock_adjust entries). */
  const adjusted = (c: DayStockChange) => c.adjusted_base ?? 0

  return (
    <Page title="Report" subtitle={data?.summary.date} actions={<DayActions summary={data?.summary ?? null} />}>
      {error && <p role="alert" className="text-red-700">{error}</p>}
      {!error && !data && <p className="text-stone-500">Loading…</p>}
      {data && (
        <>
          <DayTiles summary={data.summary} />
          {data.summary.confirmed_without_correction_pct != null && (
            <p className="card flex items-center gap-2 p-3 text-base text-stone-700">
              <Icon name="check" className="size-5 text-green-700" />
              {data.summary.confirmed_without_correction_pct}% entries pehli vaar j sachi hati
            </p>
          )}

          <h2 className="mt-2 text-xl font-extrabold">Aaj no stock badlav</h2>
          {changes.length === 0 ? (
            <p className="card p-4 text-stone-500">Aaje stock ma koi badlav nathi.</p>
          ) : (
            <>
              {/* Cards on screen. */}
              <ul className="flex flex-col gap-2 print:hidden">
                {changes.map((c) => (
                  <li key={c.product_id} className="card flex items-center gap-3 p-3">
                    <span
                      aria-hidden="true"
                      className={`flex size-11 shrink-0 items-center justify-center rounded-xl ${
                        c.net_base < 0 ? 'bg-red-50 text-red-700' : 'bg-green-50 text-green-700'
                      }`}
                    >
                      <Icon name={c.net_base < 0 ? 'arrow-down' : 'arrow-up'} className="size-5" />
                    </span>
                    <div className="min-w-0 flex-1">
                      <p className="text-lg font-bold">{c.name}</p>
                      <p className="flex flex-wrap gap-x-3 text-sm text-stone-600">
                        {c.sold_base !== 0 && <span>Vechayo {qty(c.sold_base, c.product_id, c.base_unit)}</span>}
                        {c.restocked_base !== 0 && <span>Aavyo {qty(c.restocked_base, c.product_id, c.base_unit)}</span>}
                        {adjusted(c) !== 0 && (
                          <span>
                            Sudharo {adjusted(c) > 0 ? '+' : ''}
                            {qty(adjusted(c), c.product_id, c.base_unit)}
                          </span>
                        )}
                      </p>
                    </div>
                    <span className={`text-right text-lg font-extrabold tabular-nums ${c.net_base < 0 ? 'text-red-800' : 'text-green-800'}`}>
                      {c.net_base > 0 ? '+' : ''}
                      {qty(c.net_base, c.product_id, c.base_unit)}
                    </span>
                  </li>
                ))}
              </ul>
              {/* A table on paper. */}
              <table className="hidden w-full text-left print:table">
                <thead className="text-sm text-stone-600">
                  <tr>
                    <th className="p-2 font-semibold">Maal</th>
                    <th className="p-2 text-right font-semibold">Vechayo</th>
                    <th className="p-2 text-right font-semibold">Aavyo</th>
                    <th className="p-2 text-right font-semibold">Net</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-stone-200">
                  {changes.map((c) => (
                    <tr key={c.product_id}>
                      <td className="p-2 font-semibold">{c.name}</td>
                      <td className="p-2 text-right tabular-nums">{qty(c.sold_base, c.product_id, c.base_unit)}</td>
                      <td className="p-2 text-right tabular-nums">{qty(c.restocked_base, c.product_id, c.base_unit)}</td>
                      <td className="p-2 text-right font-bold tabular-nums">
                        {c.net_base > 0 ? '+' : ''}
                        {qty(c.net_base, c.product_id, c.base_unit)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </>
          )}
        </>
      )}

      {/* The Setup status stays on the Report tab (C1.5), folded away. Not printed. */}
      <div className="mt-2 flex flex-col gap-2 print:hidden">
        <button
          type="button"
          onClick={() => setSetup((s) => !s)}
          aria-expanded={setup}
          className="card flex min-h-14 items-center gap-3 px-4 text-left text-lg font-bold"
        >
          <Icon name="settings" className="size-5 text-stone-500" />
          <span className="flex-1">Setup</span>
          <Icon name="chevron-down" className={`size-5 text-stone-500 transition ${setup ? 'rotate-180' : ''}`} />
        </button>
        {setup && (
          <>
            <SetupStatus />
            {/* The admin view (C5.4), behind a Details button. */}
            <button type="button" onClick={() => setDetails((d) => !d)} aria-expanded={details} className="btn-ghost min-h-12">
              {details ? 'Details bandh karo' : 'Details'}
            </button>
            {details && <AdminLog />}
          </>
        )}
      </div>
    </Page>
  )
}
