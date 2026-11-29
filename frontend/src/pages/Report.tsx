import { useState } from 'react'
import AdminLog from '../components/AdminLog'
import DayActions from '../components/DayActions'
import DayTiles from '../components/DayTiles'
import Page from '../components/Page'
import SetupStatus from '../components/SetupStatus'
import { qtyFromBase } from '../format'
import { useDaySummary } from '../hooks/useDaySummary'
import { useProducts } from '../hooks/useProducts'

/** The day report: the totals, the stock changes of the day, and the Setup status (C4.3, C1.5). */
export default function Report() {
  const { data, error } = useDaySummary()
  const { byId: products } = useProducts()
  const [details, setDetails] = useState(false)
  const changes = data?.summary.stock_changes ?? []

  /** Base units in the product's sale unit when the product is known, else in the base unit. */
  const qty = (base: number, productId: string, baseUnit: string) =>
    products[productId] ? qtyFromBase(base, products[productId]) : `${base} ${baseUnit}`

  return (
    <Page title={data ? `Report · ${data.summary.date}` : 'Report'}>
      <DayActions summary={data?.summary ?? null} />
      {error && <p role="alert" className="text-red-700">{error}</p>}
      {!error && !data && <p className="text-stone-500">Loading…</p>}
      {data && (
        <>
          <DayTiles summary={data.summary} />

          <h2 className="mt-2 text-lg font-bold">Aaj no stock badlav</h2>
          {changes.length === 0 ? (
            <p className="text-stone-500">Aaje stock ma koi badlav nathi.</p>
          ) : (
            <table className="w-full overflow-hidden rounded-xl border border-stone-200 bg-white text-left">
              <thead className="bg-stone-100 text-sm text-stone-600">
                <tr>
                  <th className="p-2 font-semibold">Maal</th>
                  <th className="p-2 text-right font-semibold">Vechayo</th>
                  <th className="p-2 text-right font-semibold">Aavyo</th>
                  <th className="p-2 text-right font-semibold">Net</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-stone-100">
                {changes.map((c) => (
                  <tr key={c.product_id}>
                    <td className="p-2 font-semibold">{c.name}</td>
                    <td className="p-2 text-right tabular-nums">{qty(c.sold_base, c.product_id, c.base_unit)}</td>
                    <td className="p-2 text-right tabular-nums">{qty(c.restocked_base, c.product_id, c.base_unit)}</td>
                    <td className={`p-2 text-right font-bold tabular-nums ${c.net_base < 0 ? 'text-red-800' : 'text-green-800'}`}>
                      {c.net_base > 0 ? '+' : ''}
                      {qty(c.net_base, c.product_id, c.base_unit)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </>
      )}

      {/* The Setup status panel stays at the bottom of the Report tab (C1.5). Not printed. */}
      <div className="mt-2 flex flex-col gap-3 print:hidden">
        <SetupStatus />
        {/* The admin view (C5.4), behind a Details button. */}
        <button
          type="button"
          onClick={() => setDetails((d) => !d)}
          aria-expanded={details}
          className="btn min-h-12 border-2 border-stone-300 bg-white text-stone-700"
        >
          {details ? 'Details bandh karo' : 'Details'}
        </button>
        {details && <AdminLog />}
      </div>
    </Page>
  )
}
