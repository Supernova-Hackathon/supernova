import type { ReactNode } from 'react'

type Props = {
  children: ReactNode
  /** The field path, for example "payment.amount_paise" or "items[0].qty". Used by tap-to-edit (C3.3). */
  field: string
  /** True when the field is in the draft's `uncertain` or `missing` list. Shows an amber border. */
  uncertain?: boolean
  /** Larger text for the money values. */
  strong?: boolean
}

/** One field of the draft on the confirm card. */
export default function FieldChip({ children, field, uncertain = false, strong = false }: Props) {
  return (
    <span
      data-field={field}
      title={uncertain ? 'Check this value' : undefined}
      className={`inline-flex items-center rounded-lg border-2 px-2 py-0.5 ${strong ? 'font-bold' : 'font-semibold'} ${
        uncertain ? 'border-amber-500 bg-amber-50 text-amber-900' : 'border-stone-200 bg-stone-50'
      }`}
    >
      {children}
      {uncertain && <span className="sr-only"> (uncertain)</span>}
    </span>
  )
}
