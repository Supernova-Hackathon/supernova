import { useState, type FormEvent } from 'react'
import { setStock } from '../api/client'
import { messageFor } from '../api/messages'
import type { CommitResult, Product } from '../api/types'
import { qtyFromBase } from '../format'
import Icon from './Icon'
import Sheet from './Sheet'

type Props = {
  product: Product
  onClose: () => void
  onSaved: (result: CommitResult) => void
}

/**
 * Set the stock count after a physical count. The server stores the difference as a "Stock sudharo"
 * entry, so the change stays in the day's record. The count is a whole number of the sale unit.
 */
export default function StockEditSheet({ product, onClose, onSaved }: Props) {
  const size = product.pack_units[product.unit] || 1
  const start = Math.max(0, Math.floor(product.stock_base / size))
  const [value, setValue] = useState(String(start))
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const qty = /^\d{1,7}$/.test(value.trim()) ? Number(value.trim()) : null
  const step = (d: number) => setValue(String(Math.max(0, (qty ?? start) + d)))
  const diff = qty === null ? 0 : qty - start

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault()
    if (qty === null || saving) return
    setSaving(true)
    setError(null)
    try {
      onSaved(await setStock(product.id, { qty, unit: product.unit }))
    } catch (err) {
      setError(messageFor(err))
    } finally {
      setSaving(false)
    }
  }

  return (
    <Sheet title={`${product.name} no stock`} onClose={onClose}>
      <form onSubmit={onSubmit} className="flex flex-col gap-4">
        <p className="text-lg text-stone-600">
          Hamna: <span className="font-bold text-stone-900">{qtyFromBase(product.stock_base, product)}</span>
        </p>
        <div className="flex items-center justify-center gap-3">
          <button type="button" onClick={() => step(-1)} aria-label="Ek ochhu" className="icon-btn size-14">
            <Icon name="minus" />
          </button>
          <label className="flex flex-col items-center">
            <span className="sr-only">Navo stock, {product.unit} ma</span>
            <input
              value={value}
              onChange={(e) => setValue(e.target.value.replace(/[^\d]/g, ''))}
              inputMode="numeric"
              autoComplete="off"
              aria-invalid={qty === null}
              className="h-16 w-32 rounded-2xl border-2 border-brand-600 bg-white text-center text-3xl font-extrabold tabular-nums focus:outline-none focus:ring-4 focus:ring-brand-100"
            />
            <span className="mt-1 text-base font-semibold text-stone-600">{product.unit}</span>
          </label>
          <button type="button" onClick={() => step(1)} aria-label="Ek vadhu" className="icon-btn size-14">
            <Icon name="plus" />
          </button>
        </div>
        {diff !== 0 && (
          <p className={`text-center text-lg font-semibold ${diff > 0 ? 'text-green-800' : 'text-red-800'}`}>
            {diff > 0 ? '+' : '−'}
            {Math.abs(diff)} {product.unit} badlav
          </p>
        )}
        {error && (
          <p role="alert" className="text-lg text-red-700">
            {error}
          </p>
        )}
        <button type="submit" disabled={qty === null || diff === 0 || saving} aria-busy={saving} className="btn-primary min-h-14">
          <Icon name="check" />
          {saving ? 'Saving…' : 'Stock set karo'}
        </button>
        <button type="button" onClick={onClose} className="btn-ghost min-h-12">
          Rehva do
        </button>
      </form>
    </Sheet>
  )
}
