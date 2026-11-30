import { useCallback, useEffect, useState } from 'react'
import { getStatus, isAbort } from '../api/client'
import type { StatusResponse } from '../api/types'

/**
 * GET /api/status on mount. `failed` is true if the server did not answer. `reload` reads it again and
 * returns it (null if the server did not answer): the active provider changes when one fails for a while.
 */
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

  const reload = useCallback(
    () =>
      getStatus().then(
        (st) => {
          setStatus(st)
          setFailed(false)
          return st
        },
        () => null,
      ),
    [],
  )

  return { status, failed, reload }
}
