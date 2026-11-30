import type { Entry, Product } from '../api/types'
import { rupees, when } from '../format'
import { productWord } from '../hooks/useProducts'
import { MODE_LABEL } from '../labels'
import Icon, { type IconName } from './Icon'

export const TYPE_LABEL: Record<Entry['type'], string> = {
  payment: 'Payment',
  credit_sale: 'Credit sale',
  cash_sale: 'Cash sale',
  mixed: 'Payment + Credit',
  restock: 'Stock received',
  reversal: 'Undo',
  stock_adjust: 'Stock correction',
}

const TYPE_STYLE: Record<Entry['type'], { icon: IconName; bg: string }> = {
  payment: { icon: 'arrow-down', bg: 'bg-green-100 text-green-800' },
  credit_sale: { icon: 'cart', bg: 'bg-red-100 text-red-800' },
  cash_sale: { icon: 'rupee', bg: 'bg-green-100 text-green-800' },
  mixed: { icon: 'rupee', bg: 'bg-saffron-100 text-saffron-800' },
  restock: { icon: 'truck', bg: 'bg-brand-100 text-brand-800' },
  reversal: { icon: 'undo', bg: 'bg-stone-200 text-stone-700' },
  stock_adjust: { icon: 'box', bg: 'bg-stone-200 text-stone-700' },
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
  /** True when an edit replaced this entry with a corrected copy. It is shown struck through. */
  replaced?: boolean
  /** Opens the edit sheet. Without it there is no edit button. */
  onEdit?: () => void
}

/** The ids of the entries that an Undo in `entries` cancelled (not the ones an edit replaced). */
export function reversedIds(entries: Pick<Entry, 'reverses_id' | 'replaces_id'>[]): Set<string> {
  const replaced = replacedIds(entries)
  return new Set(entries.map((e) => e.reverses_id).filter((id): id is string => !!id && !replaced.has(id)))
}

/** The ids of the entries that an edit replaced with a corrected copy. */
export function replacedIds(entries: Pick<Entry, 'replaces_id'>[]): Set<string> {
  return new Set(entries.map((e) => e.replaces_id).filter((id): id is string => !!id))
}

/**
 * The entries to list: the reversing entry that an edit writes is bookkeeping only, so it is hidden. The
 * replaced entry stays (struck through) next to its corrected copy. Undo rows stay as they were.
 */
export function visibleEntries<T extends Pick<Entry, 'type' | 'reverses_id' | 'replaces_id'>>(entries: T[]): T[] {
  const replaced = replacedIds(entries)
  return entries.filter((e) => !(e.type === 'reversal' && e.reverses_id && replaced.has(e.reverses_id)))
}

/** True if a saved entry can be corrected: not a reversal, not cancelled, not already replaced. */
export function canEdit(entry: Entry, cancelled: boolean): boolean {
  return !cancelled && !entry.replaced_by && entry.type !== 'reversal' && entry.type !== 'stock_adjust'
}

/** One entry: an icon for its type, the items, the money in and the credit, and the original sentence. */
export default function EntryRow({ entry, products, customerName, showText = true, reversed = false, replaced = false, onEdit }: Props) {
  const style = TYPE_STYLE[entry.type]
  const struck = reversed || replaced
  return (
    <div className="flex gap-3">
      <span aria-hidden="true" className={`flex size-11 shrink-0 items-center justify-center rounded-xl print:hidden ${struck ? 'bg-stone-100 text-stone-400' : style.bg}`}>
        <Icon name={style.icon} className="size-5" />
      </span>
      <div className={`flex min-w-0 flex-1 flex-col gap-0.5 ${struck ? 'text-stone-400' : ''}`}>
        <div className="flex items-baseline justify-between gap-2">
          <span className="min-w-0 font-bold">
            {reversed && <Tag tone="stone">Cancel</Tag>}
            {replaced && <Tag tone="stone">Replaced</Tag>}
            {!struck && entry.replaces_id && <Tag tone="brand">Corrected</Tag>}
            <span className={struck ? 'line-through' : ''}>{TYPE_LABEL[entry.type]}</span>
            {customerName && <span className="font-normal text-stone-500"> · {customerName}</span>}
          </span>
          <time dateTime={entry.ts} className="shrink-0 text-sm text-stone-500">
            {when(entry.ts)}
          </time>
        </div>
        <div className={struck ? 'line-through' : ''}>
          {entry.items.map((it, i) => (
            <p key={i}>
              {it.kind === 'adjust' ? (
                <>
                  {productWord(it.product_id, products)}: {it.base_qty > 0 ? '+' : ''}
                  {adjustText(it.base_qty, products[it.product_id])}
                </>
              ) : (
                <>
                  {it.qty} {it.unit} {productWord(it.product_id, products)}
                  {it.amount_paise !== 0 && <span className="text-stone-500"> — {rupees(it.amount_paise)}</span>}
                </>
              )}
            </p>
          ))}
          {entry.cash_paise !== 0 && (
            <p className={struck ? '' : 'font-semibold text-green-800'}>
              Received {rupees(entry.cash_paise)}
              {entry.mode && ` (${MODE_LABEL[entry.mode] ?? entry.mode})`}
            </p>
          )}
          {entry.credit_paise !== 0 && <p className={struck ? '' : 'font-semibold text-red-800'}>Credit {rupees(entry.credit_paise)}</p>}
        </div>
        {(showText && entry.raw_text) || onEdit ? (
          <div className="mt-1 flex items-end justify-between gap-2">
            {showText && entry.raw_text ? (
              <p className="min-w-0 text-sm italic text-stone-500 print:hidden">“{entry.raw_text}”</p>
            ) : (
              <span />
            )}
            {onEdit && (
              <button
                type="button"
                onClick={onEdit}
                aria-label={`Edit: ${TYPE_LABEL[entry.type]}${customerName ? `, ${customerName}` : ''}`}
                className="flex min-h-11 shrink-0 items-center gap-1 rounded-full border border-brand-200 bg-brand-50 px-3 text-base font-semibold text-brand-800 transition hover:bg-brand-100 active:scale-95 print:hidden"
              >
                <Icon name="edit" className="size-4" />
                Edit
              </button>
            )}
          </div>
        ) : null}
      </div>
    </div>
  )
}

function Tag({ tone, children }: { tone: 'stone' | 'brand'; children: string }) {
  return (
    <span
      className={`mr-1.5 inline-block rounded-md px-1.5 py-0.5 align-middle text-xs font-bold no-underline ${
        tone === 'brand' ? 'bg-brand-100 text-brand-800' : 'bg-stone-200 text-stone-600'
      }`}
    >
      {children}
    </span>
  )
}

/** A signed stock change in the product's sale unit when it divides evenly, else in the base unit. */
function adjustText(base: number, product: Product | undefined): string {
  if (!product) return `${base}`
  const size = product.pack_units[product.unit]
  if (size && base % size === 0) return `${base / size} ${product.unit}`
  return `${base} ${product.base_unit}`
}
