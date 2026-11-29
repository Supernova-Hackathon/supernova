import type { Entry, Product } from '../api/types'
import { rupees, when } from '../format'
import { productWord } from '../hooks/useProducts'
import { MODE_LABEL } from '../labels'

export const TYPE_LABEL: Record<Entry['type'], string> = {
  payment: 'Jama',
  credit_sale: 'Udhaar',
  cash_sale: 'Cash vechan',
  mixed: 'Jama + Udhaar',
  restock: 'Maal aavyo',
  reversal: 'Undo',
}

type Props = {
  entry: Entry
  products: Record<string, Product>
  /** The customer name, on pages that list many customers (Aaj). */
  customerName?: string
  /** Show the original sentence. */
  showText?: boolean
  /** True when a later Undo cancelled this entry. It is shown struck through. */
  reversed?: boolean
}

/** The ids of the entries that an Undo in `entries` cancelled. */
export function reversedIds(entries: Pick<Entry, 'reverses_id'>[]): Set<string> {
  return new Set(entries.map((e) => e.reverses_id).filter((id): id is string => !!id))
}

/** One entry: the date, the type, each item, the money in and the credit, and the original sentence. */
export default function EntryRow({ entry, products, customerName, showText = true, reversed = false }: Props) {
  return (
    <div className={`flex flex-col gap-1 ${reversed ? 'text-stone-400 line-through' : ''}`}>
      <div className="flex items-baseline justify-between gap-2">
        <span className="font-semibold">
          {reversed && <span className="mr-1 rounded bg-stone-200 px-1 text-xs text-stone-600 no-underline">Cancel</span>}
          {TYPE_LABEL[entry.type]}
          {customerName && <span className="font-normal text-stone-600"> · {customerName}</span>}
        </span>
        <time dateTime={entry.ts} className="shrink-0 text-sm text-stone-500">
          {when(entry.ts)}
        </time>
      </div>
      {entry.items.map((it, i) => (
        <p key={i}>
          {it.qty} {it.unit} {productWord(it.product_id, products)} — {rupees(it.amount_paise)}
        </p>
      ))}
      {entry.cash_paise !== 0 && (
        <p className="text-green-800">
          Malya {rupees(entry.cash_paise)}
          {entry.mode && ` (${MODE_LABEL[entry.mode] ?? entry.mode})`}
        </p>
      )}
      {entry.credit_paise !== 0 && <p className="text-red-800">Udhaar {rupees(entry.credit_paise)}</p>}
      {showText && entry.raw_text && <p className="text-sm text-stone-500 print:hidden">“{entry.raw_text}”</p>}
    </div>
  )
}
