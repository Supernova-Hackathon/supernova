import { useEffect, useState } from 'react'
import { getCustomers, isAbort } from '../api/client'
import DayActions from '../components/DayActions'
import DayTiles from '../components/DayTiles'
import EntryRow, { reversedIds } from '../components/EntryRow'
import Page from '../components/Page'
import { useDaySummary } from '../hooks/useDaySummary'
import { useProducts } from '../hooks/useProducts'

/** Today: the totals as tiles and each entry of the day, newest first (C4.3). */
export default function Aaj() {
  const { data, error } = useDaySummary()
  const { byId: products } = useProducts()
  const [names, setNames] = useState<Record<string, string>>({})

  useEffect(() => {
    const ctrl = new AbortController()
    getCustomers({ signal: ctrl.signal })
      .then((cs) => setNames(Object.fromEntries(cs.map((c) => [c.id, c.name]))))
      .catch((e: unknown) => {
        // The names are extra information: the entries still show without them.
        if (!isAbort(e)) setNames({})
      })
    return () => ctrl.abort()
  }, [])

  const undone = reversedIds(data?.entries ?? [])

  return (
    <Page title={data ? `Aaj · ${data.summary.date}` : 'Aaj'}>
      <DayActions summary={data?.summary ?? null} />
      {error && <p role="alert" className="text-red-700">{error}</p>}
      {!error && !data && <p className="text-stone-500">Loading…</p>}
      {data && (
        <>
          <DayTiles summary={data.summary} />
          <h2 className="mt-2 text-lg font-bold">Aaj ni entries</h2>
          {data.entries.length === 0 && <p className="text-stone-500">Aaje haju koi entry nathi.</p>}
          {/* The server sends the entries of the day newest first. An undone entry is struck through:
              the Entries tile does not count it or its Undo. */}
          <ol className="flex flex-col gap-2">
            {data.entries.map((e) => (
              <li key={e.id} className="break-inside-avoid rounded-xl border border-stone-200 bg-white p-3">
                <EntryRow
                  entry={e}
                  products={products}
                  customerName={e.customer_id ? (names[e.customer_id] ?? e.customer_id) : undefined}
                  reversed={undone.has(e.id)}
                />
              </li>
            ))}
          </ol>
        </>
      )}
    </Page>
  )
}
