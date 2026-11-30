import { useCallback, useEffect, useState } from 'react'
import { getSummaryToday, isAbort } from '../api/client'
import { messageFor } from '../api/messages'
import type { SummaryResponse } from '../api/types'

/** GET /api/summary/today: the day totals (Person A computes them) and the entries. `reload` reads again. */
export function useDaySummary() {
  const [data, setData] = useState<SummaryResponse | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [tick, setTick] = useState(0)

  useEffect(() => {
    const ctrl = new AbortController()
    getSummaryToday({ signal: ctrl.signal })
      .then((d) => {
        setData(d)
        setError(null)
      })
      .catch((e: unknown) => {
        if (!isAbort(e)) setError(messageFor(e))
      })
    return () => ctrl.abort()
  }, [tick])

  const reload = useCallback(() => setTick((t) => t + 1), [])
  return { data, error, reload }
}
