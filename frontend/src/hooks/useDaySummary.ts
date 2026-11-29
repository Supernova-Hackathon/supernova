import { useEffect, useState } from 'react'
import { getSummaryToday, isAbort } from '../api/client'
import { messageFor } from '../api/messages'
import type { SummaryResponse } from '../api/types'

/** GET /api/summary/today once on mount: the day totals (Person A computes them) and the entries. */
export function useDaySummary() {
  const [data, setData] = useState<SummaryResponse | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    const ctrl = new AbortController()
    getSummaryToday({ signal: ctrl.signal })
      .then(setData)
      .catch((e: unknown) => {
        if (!isAbort(e)) setError(messageFor(e))
      })
    return () => ctrl.abort()
  }, [])

  return { data, error }
}
