import { useCallback, useEffect, useState } from 'react'
import { getProducts, isAbort } from '../api/client'
import { messageFor } from '../api/messages'
import type { Product } from '../api/types'

/** The products from GET /api/products, as a list and by id. `reload` reads them again. */
export function useProducts() {
  const [products, setProducts] = useState<Product[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [tick, setTick] = useState(0)

  useEffect(() => {
    const ctrl = new AbortController()
    getProducts({ signal: ctrl.signal })
      .then((p) => {
        setProducts(p)
        setError(null)
      })
      .catch((e: unknown) => {
        if (!isAbort(e)) setError(messageFor(e))
      })
    return () => ctrl.abort()
  }, [tick])

  const reload = useCallback(() => setTick((t) => t + 1), [])
  const byId = Object.fromEntries((products ?? []).map((p) => [p.id, p])) as Record<string, Product>
  return { products, byId, error, reload }
}

/** The short spoken name of a product, for example "tel" for Oil. Falls back to the name, then the id. */
export function productWord(id: string | null | undefined, byId: Record<string, Product>): string {
  if (!id) return ''
  const p = byId[id]
  return p?.aliases[0] ?? p?.name ?? id
}
