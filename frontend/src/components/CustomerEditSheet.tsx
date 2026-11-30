import { useState, type FormEvent } from 'react'
import { updateCustomer } from '../api/client'
import { messageFor } from '../api/messages'
import type { Customer } from '../api/types'
import Icon from './Icon'
import Sheet from './Sheet'

type Props = {
  customer: Customer
  onClose: () => void
  onSaved: (customer: Customer) => void
}

/** Change a customer's name or phone. The old name stays as an alias, so voice still finds them. */
export default function CustomerEditSheet({ customer, onClose, onSaved }: Props) {
  const [name, setName] = useState(customer.name)
  const [phone, setPhone] = useState(customer.phone ?? '')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const cleanPhone = phone.replace(/[\s-]/g, '')
  const phoneOk = cleanPhone === '' || /^\+?\d{10,13}$/.test(cleanPhone)
  const changed = name.trim() !== customer.name || cleanPhone !== (customer.phone ?? '')

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault()
    if (!name.trim() || !phoneOk || !changed || saving) return
    setSaving(true)
    setError(null)
    try {
      const body: { name?: string; phone?: string | null } = {}
      if (name.trim() !== customer.name) body.name = name.trim()
      if (cleanPhone !== (customer.phone ?? '')) body.phone = cleanPhone || null
      onSaved(await updateCustomer(customer.id, body))
    } catch (err) {
      setError(messageFor(err))
    } finally {
      setSaving(false)
    }
  }

  return (
    <Sheet title="Grahak ni vigat" onClose={onClose}>
      <form onSubmit={onSubmit} className="flex flex-col gap-4">
        <label className="flex flex-col gap-1.5">
          <span className="flex items-center gap-1.5 font-semibold text-stone-700">
            <Icon name="user" className="size-5" />
            Naam
          </span>
          <input value={name} onChange={(e) => setName(e.target.value)} autoComplete="off" className="field" required />
        </label>
        <label className="flex flex-col gap-1.5">
          <span className="flex items-center gap-1.5 font-semibold text-stone-700">
            <Icon name="phone" className="size-5" />
            Phone (WhatsApp mate)
          </span>
          <input
            value={phone}
            onChange={(e) => setPhone(e.target.value)}
            inputMode="tel"
            autoComplete="off"
            placeholder="98xxxxxxxx"
            aria-invalid={!phoneOk}
            className="field"
          />
          {!phoneOk && <span className="text-base text-red-700">10 aankda no phone number lakho.</span>}
        </label>
        {name.trim() !== customer.name && (
          <p className="text-base text-stone-500">Junu naam "{customer.name}" pan olkhashe, etle bolvama vandho nahi.</p>
        )}
        {error && (
          <p role="alert" className="text-lg text-red-700">
            {error}
          </p>
        )}
        <button type="submit" disabled={!name.trim() || !phoneOk || !changed || saving} aria-busy={saving} className="btn-primary min-h-14">
          <Icon name="check" />
          {saving ? 'Saving…' : 'Save karo'}
        </button>
        <button type="button" onClick={onClose} className="btn-ghost min-h-12">
          Rehva do
        </button>
      </form>
    </Sheet>
  )
}
