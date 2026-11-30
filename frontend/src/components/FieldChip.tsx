import { useState, type FormEvent, type ReactNode } from 'react'

/** Tap-to-edit settings for one chip (C3.3). Without it the chip is plain text. */
export type ChipEdit = {
  /** True while this chip shows its input. Only one chip on the card is open at a time. */
  open: boolean
  /** The value to start the input with, for example "450" for ₹450. */
  initial: string
  /** "numeric" for amounts and quantities. */
  inputMode?: 'numeric' | 'text'
  onOpen: () => void
  onCancel: () => void
  /** Send the typed value as it is. The server reads it; the browser does no money math. */
  onSubmit: (value: string) => void
  busy?: boolean
}

type Props = {
  children: ReactNode
  /** The field path, for example "payment.amount_paise" or "items[0].qty". Sent to the edit route. */
  field: string
  /** True when the field is in the draft's `uncertain` or `missing` list. Shows an amber border. */
  uncertain?: boolean
  /** Larger text for the money values. */
  strong?: boolean
  edit?: ChipEdit
}

const chipClass = (uncertain: boolean, strong: boolean) =>
  `inline-flex items-center rounded-lg border-2 px-2 py-0.5 ${strong ? 'font-bold' : 'font-semibold'} ${
    uncertain ? 'border-amber-500 bg-amber-50 text-amber-900' : 'border-stone-200 bg-stone-50'
  }`

/** One field of the draft on the confirm card. With `edit`, a tap opens an input for this field only. */
export default function FieldChip({ children, field, uncertain = false, strong = false, edit }: Props) {
  if (edit?.open) return <ChipInput field={field} edit={edit} />

  const content = (
    <>
      {children}
      {uncertain && <span className="sr-only"> (uncertain)</span>}
    </>
  )
  if (!edit) {
    return (
      <span data-field={field} title={uncertain ? 'Check this value' : undefined} className={chipClass(uncertain, strong)}>
        {content}
      </span>
    )
  }
  return (
    <button
      type="button"
      data-field={field}
      onClick={edit.onOpen}
      disabled={edit.busy}
      aria-label={`Change ${field}`}
      title={uncertain ? 'Check this value — tap to change' : 'Tap to change'}
      className={`${chipClass(uncertain, strong)} min-h-11 underline decoration-dotted underline-offset-4 active:bg-stone-200`}
    >
      {content}
    </button>
  )
}

function ChipInput({ field, edit }: { field: string; edit: ChipEdit }) {
  const [value, setValue] = useState(edit.initial)
  const onSubmit = (e: FormEvent) => {
    e.preventDefault()
    const v = value.trim()
    if (v) edit.onSubmit(v)
  }
  return (
    <form onSubmit={onSubmit} className="inline-flex flex-wrap items-center gap-1 align-middle">
      <label htmlFor={`edit-${field}`} className="sr-only">
        New value for {field}
      </label>
      <input
        id={`edit-${field}`}
        value={value}
        onChange={(e) => setValue(e.target.value)}
        onKeyDown={(e) => e.key === 'Escape' && edit.onCancel()}
        inputMode={edit.inputMode ?? 'text'}
        autoFocus
        autoComplete="off"
        className="min-h-11 w-28 rounded-lg border-2 border-brand-700 px-2 text-lg"
      />
      <button
        type="submit"
        disabled={edit.busy || !value.trim()}
        className="min-h-11 rounded-lg bg-brand-700 px-3 text-base font-semibold text-white disabled:bg-stone-300"
      >
        Send
      </button>
      <button
        type="button"
        onClick={edit.onCancel}
        aria-label="Cancel the change"
        className="min-h-11 rounded-lg border border-stone-300 px-3 text-base"
      >
        ✕
      </button>
    </form>
  )
}
