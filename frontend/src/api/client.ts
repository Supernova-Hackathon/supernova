import type { StatusResponse } from './types'

/** GET a JSON route under /api. nginx (port 8080) or the Vite dev proxy sends it to FastAPI. */
async function getJson<T>(path: string, signal?: AbortSignal): Promise<T> {
  const res = await fetch(`/api${path}`, { signal, headers: { Accept: 'application/json' } })
  if (!res.ok) throw new Error(`${path}: HTTP ${res.status}`)
  return (await res.json()) as T
}

export const getStatus = (signal?: AbortSignal) => getJson<StatusResponse>('/status', signal)
