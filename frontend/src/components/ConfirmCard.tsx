import { Fragment, useEffect, useState } from 'react'
import type { Draft, DraftLine, Product } from '../api/types'
import { rupees, rupeesInput } from '../format'
import { productWord } from '../hooks/useProducts'
import { MODE_LABEL, PARSER_LABEL, STT_LABEL } from '../labels'
import FieldChip, { type ChipEdit } from './FieldChip'
import Icon from './Icon'

type Props = {
  draft: Draft
  products: Record<string, Product>
  /** Confirm and Save. The card disables the button while `saving` is true. */
  onSave: () => void
  /** Puts the sentence in the text box to change it. Without it there is no Edit button. */
  onEdit?: () => void
  saving: boolean
  /** The save button text. Default "Confirm and Save". */
  saveLabel?: string
  /** Tap-to-edit (C3.3): send one field and its new value. Without it the chips are plain text. */
  onFieldEdit?: (field: string, value: string) => void
  /** True while an edit is on its way. */
  editing?: boolean
}

/** Builds the tap-to-edit settings of one chip, or undefined when the card is not editable. */
type EditFor = (field: string, initial: string, inputMode?: 'numeric' | 'text') => ChipEdit | undefined

/**
 * The field paths of the draft follow the extraction schema (PLAN.md section 6.1):
 * "customer", "payment.amount_paise", "payment.mode", "items[i].qty", "items[i].product_id".
 * The payment line is `payment`. The other lines are `items[0]`, `items[1]`, ... in their order.
 */
function linePaths(lines: DraftLine[]): string[] {
  let item = 0
  return lines.map((l) => (l.kind === 'payment' ? 'payment' : `items[${item++}]`))
}

/** True if `path` or a field inside it is uncertain or missing. "amount" and "items" are missing-list words. */
function flagged(draft: Draft, path: string, productId?: string | null): boolean {
  const hit = (p: string) => p === path || p.startsWith(`${path}.`) || path.startsWith(`${p}.`)
  if (draft.uncertain.some(hit) || draft.missing.some(hit)) return true
  // "amount" in uncertain: a stated total does not match qty × rate (draft_builder). Check every amount.
  if (path.endsWith('.amount_paise') && draft.uncertain.includes('amount')) return true
  // "amount" in missing: the payment has no amount (rules_parser).
  if (path.startsWith('payment') && draft.missing.includes('amount')) return true
  // "pack_size:<product>:<unit>" in missing: the size of that unit is not known. Check the quantity.
  if (productId && path.endsWith('.qty') && draft.missing.some((m) => m.startsWith(`pack_size:${productId}:`))) return true
  return path.startsWith('items[') && draft.missing.includes('items')
}

/**
 * The confirm card (C2.2). Every number comes from the server. The card only arranges and formats
 * them: it never adds, subtracts or computes an amount.
 */
export default function ConfirmCard({ draft, products, onSave, onEdit, saving, saveLabel = 'Confirm and Save', onFieldEdit, editing = false }: Props) {
  const paths = linePaths(draft.lines)
  const customer = draft.customer
  const name = customer?.name ?? ''
  const [openField, setOpenField] = useState<string | null>(null)

  // A new card from the server closes the open chip.
  useEffect(() => setOpenField(null), [draft])

  const editFor: EditFor = (field, initial, inputMode = 'text') =>
    onFieldEdit && {
      open: openField === field,
      initial,
      inputMode,
      busy: editing || saving,
      onOpen: () => setOpenField(field),
      onCancel: () => setOpenField(null),
      onSubmit: (value) => onFieldEdit(field, value),
    }

  return (
    <article aria-label="Confirm the entry" className="flex flex-col gap-3">
      <div className="flex flex-col gap-4 rounded-2xl border-2 border-brand-600 bg-white p-4 shadow-card">
        {customer && (
          <div className="text-2xl">
            <FieldChip
              field="customer"
              uncertain={flagged(draft, 'customer')}
              strong
              edit={editFor('customer', customer.name)}
            >
              {customer.name}
            </FieldChip>
          </div>
        )}
        {!customer && flagged(draft, 'customer') && (
          <FieldChip field="customer" uncertain edit={editFor('customer', '')}>
            Customer?
          </FieldChip>
        )}

        <ul className="flex flex-col gap-3 text-lg">
          {draft.lines.map((line, i) => (
            <li key={i} className="leading-loose">
              <LineText line={line} path={paths[i]} name={name} draft={draft} products={products} editFor={editFor} />
            </li>
          ))}
        </ul>

        {customer && draft.balance_after_paise != null && <BalanceLine draft={draft} />}

        {draft.stock_changes.length > 0 && (
          <ul className="flex flex-col gap-1 text-lg text-stone-700">
            {draft.stock_changes.map((s) => (
              <li key={s.product_id}>
                <span className="font-semibold">{productWord(s.product_id, products)}</span> {s.before} →{' '}
                <span className="font-bold">{s.after}</span> {s.unit}
              </li>
            ))}
          </ul>
        )}

        <p className="text-sm text-stone-500">
          {STT_LABEL[draft.stt_provider]} · Parser:{' '}
          <span className="font-semibold text-stone-700">{PARSER_LABEL[draft.parser]}</span>
        </p>

        {onFieldEdit && <p className="text-sm text-stone-500">Koi pan vigat badalva mate tena par tap karo.</p>}

        <div className="flex flex-col gap-2">
          <button
            type="button"
            onClick={onSave}
            disabled={saving || editing || openField !== null || draft.missing.length > 0}
            aria-busy={saving}
            className="btn-primary min-h-16 w-full shadow"
          >
            <Icon name="check" />
            {saving ? 'Saving…' : saveLabel}
          </button>
          {onEdit && (
            <button type="button" onClick={onEdit} disabled={saving} className="btn-secondary min-h-14 w-full">
              <Icon name="edit" className="size-5" />
              Edit
            </button>
          )}
        </div>
      </div>
    </article>
  )
}

/** One line in words, with each field as a chip. "Ramesh Bhai pase thi ₹450 malya (cash)". */
function LineText({
  line,
  path,
  name,
  draft,
  products,
  editFor,
}: {
  line: DraftLine
  path: string
  name: string
  draft: Draft
  products: Record<string, Product>
  editFor: EditFor
}) {
  const amountField = `${path}.amount_paise`
  const amount = (
    <FieldChip
      field={amountField}
      uncertain={flagged(draft, amountField)}
      strong
      edit={line.kind === 'payment' ? editFor(amountField, rupeesInput(line.amount_paise), 'numeric') : undefined}
    >
      {rupees(line.amount_paise)}
    </FieldChip>
  )

  if (line.kind === 'payment') {
    return (
      <>
        {name} pase thi {amount} malya
        {line.mode && (
          <>
            {' '}
            <FieldChip field="payment.mode" uncertain={flagged(draft, 'payment.mode')} edit={editFor('payment.mode', line.mode)}>
              {MODE_LABEL[line.mode] ?? line.mode}
            </FieldChip>
          </>
        )}
      </>
    )
  }

  const goods = (
    <>
      <FieldChip
        field={`${path}.qty`}
        uncertain={flagged(draft, `${path}.qty`, line.product_id)}
        edit={editFor(`${path}.qty`, line.qty != null ? String(line.qty) : '', 'numeric')}
      >
        {line.qty ?? '?'} {line.unit ?? ''}
      </FieldChip>{' '}
      <FieldChip
        field={`${path}.product_id`}
        uncertain={flagged(draft, `${path}.product_id`)}
        edit={editFor(`${path}.product_id`, productWord(line.product_id, products))}
      >
        {productWord(line.product_id, products) || '?'}
      </FieldChip>
    </>
  )
  const rate = line.rate_paise != null && <span className="text-base text-stone-500"> @ {rupees(line.rate_paise)}</span>

  switch (line.kind) {
    case 'credit_sale':
      return (
        <>
          {name} ne {goods} udhaar — {amount}
          {rate}
        </>
      )
    case 'cash_sale':
      return (
        <>
          {goods} cash ma vechyu — {amount}
          {rate}
        </>
      )
    case 'restock':
      return <>{goods} aavya</>
  }
}

/** "₹1,250 − ₹450 + ₹3,700 = ₹4,500". Each term is a value from the draft; nothing is computed here. */
function BalanceLine({ draft }: { draft: Draft }) {
  const terms = draft.lines.filter((l) => l.kind === 'payment' || l.kind === 'credit_sale')
  const after = draft.balance_after_paise ?? 0
  return (
    <div className="rounded-xl bg-brand-50 px-3 py-3">
      <p className="text-sm text-stone-600">Baaki</p>
      <p className="text-2xl font-bold tabular-nums" aria-label="Balance">
        {rupees(draft.customer!.balance_before_paise)}
        {terms.map((l, i) => (
          <Fragment key={i}>
            {' '}
            {l.kind === 'payment' ? '−' : '+'} {rupees(l.amount_paise)}
          </Fragment>
        ))}{' '}
        = <span className="text-brand-800">{rupees(after)}</span>
      </p>
      {after < 0 && <p className="text-base text-stone-600">{rupees(Math.abs(after))} advance jama</p>}
    </div>
  )
}
