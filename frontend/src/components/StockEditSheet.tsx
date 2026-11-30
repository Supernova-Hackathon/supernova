import { useState, type FormEvent } from 'react'
import { setStock, updateProduct } from '../api/client'
import { messageFor } from '../api/messages'
import type { CommitResult, Product } from '../api/types'
import { paiseFromInput, qtyFromBase, rupees, rupeesInput } from '../format'
import Icon from './Icon'
import Sheet from './Sheet'

type Props = {
  product: Product
  onClose: () => void
  onSaved: (result: CommitResult) => void
  /** The price was saved. The sheet stays open, so the stock can still be set. */
  onPriceSaved: (product: Product) => void
}

/**
 * Set the price and the stock count of one product. Each has its own Save button and its own request:
 * saving the price never sends the count, and setting the count never sends the price.
 *
 * The count is a whole number of the sale unit. The server stores the difference as a "Stock sudharo"
 * entry, so the change stays in the day's record.
 */
export default function StockEditSheet({ product, onClose, onSaved, onPriceSaved }: Props) {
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
    <Sheet title={product.name} onClose={onClose}>
      <div className="flex flex-col gap-6">
        <PriceForm product={product} onSaved={onPriceSaved} />

        <form onSubmit={onSubmit} className="flex flex-col gap-4 border-t border-stone-100 pt-5">
          <p className="flex items-center gap-1.5 font-semibold text-stone-700">
            <Icon name="box" className="size-5" />
            Stock
          </p>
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
        </form>

        <button type="button" onClick={onClose} className="btn-ghost min-h-12">
          Rehva do
        </button>
      </div>
    </Sheet>
  )
}

/** The price of one sale unit, in rupees as typed ("1850" or "45.50"). Sent as integer paise. */
function PriceForm({ product, onSaved }: { product: Product; onSaved: (p: Product) => void }) {
  const [saved, setSaved] = useState(product.price_paise)
  const [value, setValue] = useState(saved === null ? '' : rupeesInput(saved))
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const paise = paiseFromInput(value)
  const changed = paise !== null && paise !== saved

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault()
    if (paise === null || !changed || saving) return
    setSaving(true)
    setError(null)
    try {
      const updated = await updateProduct(product.id, { price_paise: paise })
      setSaved(updated.price_paise)
      onSaved(updated)
    } catch (err) {
      setError(messageFor(err))
    } finally {
      setSaving(false)
    }
  }

  return (
    <form onSubmit={onSubmit} className="flex flex-col gap-3">
      <label className="flex flex-col gap-1.5">
        <span className="flex items-center gap-1.5 font-semibold text-stone-700">
          <Icon name="rupee" className="size-5" />
          Bhav (1 {product.unit} no)
        </span>
        <span className="relative block">
          <span aria-hidden="true" className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-lg font-bold text-stone-500">
            ₹
          </span>
          <input
            value={value}
            onChange={(e) => setValue(e.target.value.replace(/[^\d.]/g, ''))}
            inputMode="decimal"
            autoComplete="off"
            placeholder="0"
            aria-invalid={value !== '' && paise === null}
            className="field pl-9 text-xl font-bold tabular-nums"
          />
        </span>
        {value !== '' && paise === null && <span className="text-base text-red-700">Fakt rakam lakho, jem ke 1850 ke 45.50.</span>}
        {saved === null && <span className="text-base text-amber-800">Aa vastu no bhav nathi. Bhav vagar vechi shakashe nahi.</span>}
      </label>
      {error && (
        <p role="alert" className="text-lg text-red-700">
          {error}
        </p>
      )}
      <button type="submit" disabled={!changed || saving} aria-busy={saving} className="btn-secondary min-h-12">
        <Icon name="check" />
        {saving ? 'Saving…' : changed ? `Bhav ${rupees(paise ?? 0)} karo` : 'Bhav save karo'}
      </button>
    </form>
  )
}
