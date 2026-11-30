import { useState, type FormEvent } from 'react'
import { createProduct } from '../api/client'
import { messageFor } from '../api/messages'
import type { Product } from '../api/types'
import { paiseFromInput, rupees } from '../format'
import Icon from './Icon'
import Sheet from './Sheet'

type Props = {
  onClose: () => void
  onSaved: (product: Product) => void
}

/** Unit words to tap. Any other word can be typed. */
const UNITS = ['packet', 'kg', 'litre', 'peti', 'dabba', 'bori', 'piece']

/**
 * Add a new product: name, sale unit, price of one unit and the opening stock. The price is sent as
 * integer paise. The opening stock is saved as a "Stock set" entry of the day.
 */
export default function ProductAddSheet({ onClose, onSaved }: Props) {
  const [name, setName] = useState('')
  const [unit, setUnit] = useState('packet')
  const [price, setPrice] = useState('')
  const [count, setCount] = useState('0')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const paise = paiseFromInput(price)
  const qty = /^\d{1,7}$/.test(count.trim()) ? Number(count.trim()) : null
  const unitOk = /^[^\d\s]+$/.test(unit.trim())
  const ready = !!name.trim() && unitOk && paise !== null && qty !== null

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault()
    if (!ready || saving || paise === null || qty === null) return
    setSaving(true)
    setError(null)
    try {
      onSaved(await createProduct({ name: name.trim(), unit: unit.trim().toLowerCase(), price_paise: paise, qty }))
    } catch (err) {
      setError(messageFor(err))
    } finally {
      setSaving(false)
    }
  }

  return (
    <Sheet title="Navi vastu" onClose={onClose}>
      <form onSubmit={onSubmit} className="flex flex-col gap-4">
        <label className="flex flex-col gap-1.5">
          <span className="flex items-center gap-1.5 font-semibold text-stone-700">
            <Icon name="box" className="size-5" />
            Naam
          </span>
          <input value={name} onChange={(e) => setName(e.target.value)} autoComplete="off" placeholder="Ghee" className="field" required />
        </label>

        <fieldset className="flex flex-col gap-1.5">
          <legend className="mb-1.5 font-semibold text-stone-700">Kai rite vecho chho? (unit)</legend>
          <div className="flex flex-wrap gap-2">
            {UNITS.map((u) => (
              <button key={u} type="button" onClick={() => setUnit(u)} aria-pressed={unit === u} className={unit === u ? 'chip-on' : 'chip-off'}>
                {u}
              </button>
            ))}
          </div>
          <input
            value={unit}
            onChange={(e) => setUnit(e.target.value)}
            autoComplete="off"
            aria-label="Biju unit"
            aria-invalid={!unitOk}
            className="field"
          />
          {!unitOk && <span className="text-base text-red-700">Unit ek shabd ma lakho, jem ke packet.</span>}
        </fieldset>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <label className="flex flex-col gap-1.5">
            <span className="flex items-center gap-1.5 font-semibold text-stone-700">
              <Icon name="rupee" className="size-5" />
              Bhav (1 {unit.trim() || 'unit'} no)
            </span>
            <span className="relative block">
              <span aria-hidden="true" className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-lg font-bold text-stone-500">
                ₹
              </span>
              <input
                value={price}
                onChange={(e) => setPrice(e.target.value.replace(/[^\d.]/g, ''))}
                inputMode="decimal"
                autoComplete="off"
                placeholder="0"
                aria-invalid={price !== '' && paise === null}
                className="field pl-9 tabular-nums"
                required
              />
            </span>
            {price !== '' && paise === null && <span className="text-base text-red-700">Fakt rakam lakho, jem ke 45.50.</span>}
          </label>
          <label className="flex flex-col gap-1.5">
            <span className="flex items-center gap-1.5 font-semibold text-stone-700">
              <Icon name="box" className="size-5" />
              Hamna stock ({unit.trim() || 'unit'})
            </span>
            <input
              value={count}
              onChange={(e) => setCount(e.target.value.replace(/[^\d]/g, ''))}
              inputMode="numeric"
              autoComplete="off"
              aria-invalid={qty === null}
              className="field tabular-nums"
            />
          </label>
        </div>

        {error && (
          <p role="alert" className="text-lg text-red-700">
            {error}
          </p>
        )}
        <button type="submit" disabled={!ready || saving} aria-busy={saving} className="btn-primary min-h-14">
          <Icon name="plus" />
          {saving ? 'Saving…' : paise !== null && name.trim() ? `${name.trim()} umero · ${rupees(paise)}` : 'Umero'}
        </button>
        <button type="button" onClick={onClose} className="btn-ghost min-h-12">
          Rehva do
        </button>
      </form>
    </Sheet>
  )
}
