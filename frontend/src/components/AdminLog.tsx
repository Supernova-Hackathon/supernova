import { useCallback, useEffect, useState } from 'react'
import { getAdminLog, getSummaryToday, isAbort } from '../api/client'
import { messageFor } from '../api/messages'
import type { AdminLog as AdminLogData, DaySummary } from '../api/types'

const TIME = new Intl.DateTimeFormat('en-IN', { hour: 'numeric', minute: '2-digit', second: '2-digit' })
const time = (iso: string) => {
  const d = new Date(iso)
  return Number.isNaN(d.getTime()) ? iso : TIME.format(d)
}
const ms = (v: number | null | undefined) => (v == null ? '—' : `${v} ms`)

/**
 * The admin view (C5.4): each provider call, the three stage times of each turn, and the correction
 * rate of the day. Person A keeps the log in server memory (the last 100 of each, A5.1): it starts
 * empty after a restart. Names and milliseconds only: no text, no audio, no key.
 */
export default function AdminLog() {
  const [log, setLog] = useState<AdminLogData | null>(null)
  const [day, setDay] = useState<DaySummary | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [tick, setTick] = useState(0)
  const refresh = useCallback(() => setTick((t) => t + 1), [])

  useEffect(() => {
    const ctrl = new AbortController()
    Promise.all([getAdminLog({ signal: ctrl.signal }), getSummaryToday({ signal: ctrl.signal })])
      .then(([l, s]) => {
        setLog(l)
        setDay(s.summary)
        setError(null)
      })
      .catch((e: unknown) => {
        if (!isAbort(e)) setError(messageFor(e))
      })
    return () => ctrl.abort()
  }, [tick])

  return (
    <section aria-labelledby="admin-log" className="flex flex-col gap-3 rounded-xl border border-stone-200 bg-white p-4">
      <div className="flex items-center justify-between gap-2">
        <h2 id="admin-log" className="text-lg font-bold">
          Details
        </h2>
        <button
          type="button"
          onClick={refresh}
          className="min-h-12 rounded-lg border border-brand-700 px-3 text-base font-semibold text-brand-800"
        >
          Refresh
        </button>
      </div>

      {error && <p role="alert" className="text-red-700">{error}</p>}
      {!error && !log && <p className="text-stone-500">Loading…</p>}

      {day && (
        <p className="rounded-lg bg-stone-100 p-3">
          <span className="block text-sm text-stone-600">Correction rate (aaje)</span>
          {day.confirmed_without_correction_pct == null ? (
            <span className="font-semibold">Haju koi entry nathi.</span>
          ) : (
            <>
              <span className="text-2xl font-bold">{day.confirmed_without_correction_pct}%</span>{' '}
              <span>bina sudharo confirm</span>
              <span className="block text-sm text-stone-600">
                {day.corrections} sudharo · {day.txn_count} entry
              </span>
            </>
          )}
        </p>
      )}

      {log && (
        <>
          <h3 className="font-bold">Provider calls ({log.calls.length})</h3>
          {log.calls.length === 0 ? (
            <p className="text-stone-500">Haju koi call nathi.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="text-stone-600">
                  <tr>
                    <th className="py-1 pr-2 font-semibold">Time</th>
                    <th className="py-1 pr-2 font-semibold">Kaam</th>
                    <th className="py-1 pr-2 font-semibold">Provider</th>
                    <th className="py-1 pr-2 font-semibold">Result</th>
                    <th className="py-1 text-right font-semibold">ms</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-stone-100">
                  {log.calls.map((c, i) => (
                    <tr key={i}>
                      <td className="py-1 pr-2 tabular-nums">{time(c.at)}</td>
                      <td className="py-1 pr-2">{c.capability}</td>
                      <td className="py-1 pr-2">
                        {c.provider}
                        {c.model && <span className="block text-xs text-stone-500">{c.model}</span>}
                      </td>
                      <td className={`py-1 pr-2 ${c.result === 'ok' ? 'text-green-800' : 'text-amber-800'}`}>{c.result}</td>
                      <td className="py-1 text-right tabular-nums">{c.ms}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          <h3 className="font-bold">Turns ({log.turns.length})</h3>
          {log.turns.length === 0 ? (
            <p className="text-stone-500">Haju koi turn nathi.</p>
          ) : (
            <ul className="flex flex-col gap-2 text-sm">
              {log.turns.map((t, i) => (
                <li key={i} className="rounded-lg border border-stone-100 p-2">
                  <div className="flex justify-between gap-2">
                    <span className="tabular-nums">{time(t.at)}</span>
                    <span className="text-stone-600">{t.stt_provider ?? '—'}</span>
                  </div>
                  <dl className="mt-1 grid grid-cols-3 gap-1 tabular-nums">
                    <div>
                      <dt className="text-xs text-stone-500">Speech</dt>
                      <dd>{ms(t.stt_ms)}</dd>
                    </div>
                    <div>
                      <dt className="text-xs text-stone-500">Parse</dt>
                      <dd>{ms(t.parse_ms)}</dd>
                    </div>
                    <div>
                      <dt className="text-xs text-stone-500">Save</dt>
                      <dd>{ms(t.commit_ms)}</dd>
                    </div>
                  </dl>
                </li>
              ))}
            </ul>
          )}
          <p className="text-xs text-stone-500">Log server ni memory ma chhe: restart pachhi khali thay.</p>
        </>
      )}
    </section>
  )
}
