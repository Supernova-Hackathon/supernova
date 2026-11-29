import { useEffect, useState } from 'react'
import { getStatus, isAbort } from '../api/client'
import type { StatusResponse } from '../api/types'

/** GET /api/status once on mount. `failed` is true if the server did not answer. */
export function useStatus() {
  const [status, setStatus] = useState<StatusResponse | null>(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    const ctrl = new AbortController()
    getStatus({ signal: ctrl.signal })
      .then(setStatus)
      .catch((e: unknown) => {
        if (!isAbort(e)) setFailed(true)
      })
    return () => ctrl.abort()
  }, [])

  return { status, failed }
}
