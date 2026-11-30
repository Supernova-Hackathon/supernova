import { useEffect, useRef, useState } from 'react'
import { commit, editDraft, entryDraft, turn } from '../api/client'
import { messageFor } from '../api/messages'
import type { Candidate, CommitResult, Draft, Entry, Product, TurnResponse } from '../api/types'
import { fieldError, fieldValue } from '../pages/Bolo'
import { replyForm } from '../voice/language'
import ConfirmCard from './ConfirmCard'
import Icon from './Icon'
import Sheet from './Sheet'

type Props = {
  entry: Entry
  products: Record<string, Product>
  onClose: () => void
  /** Called after the corrected copy is saved. The page reloads its data. */
  onSaved: (result: CommitResult) => void
}

/**
 * Correct a saved entry. The server opens a draft with the entry's values; each chip on the card can be
 * changed. Saving cancels the old entry and stores the corrected copy in one write, so the balance, the
 * stock and the day totals all move together. The old entry stays in the history, struck through.
 */
export default function EditEntrySheet({ entry, products, onClose, onSaved }: Props) {
  const [draft, setDraft] = useState<Draft | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [info, setInfo] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [saving, setSaving] = useState(false)
  const [candidates, setCandidates] = useState<Candidate[]>([])
  const [askNew, setAskNew] = useState(false)
  const savingRef = useRef(false)

  useEffect(() => {
    const ctrl = new AbortController()
    entryDraft(entry, { signal: ctrl.signal })
      .then(show)
      .catch((e: unknown) => {
        if (!(e instanceof DOMException && e.name === 'AbortError')) setError(messageFor(e))
      })
    return () => ctrl.abort()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [entry.id])

  function show(res: TurnResponse) {
    if (res.draft) setDraft(res.draft)
    setCandidates(res.action === 'choose' && res.draft ? res.candidates : [])
    setAskNew(res.action === 'new_customer' && !!res.draft)
    if (res.error) setError(res.say || res.error.message)
    else {
      setError(null)
      setInfo(res.action === 'confirm' ? null : res.say || null)
    }
  }

  const run = async (call: () => Promise<TurnResponse>) => {
    setBusy(true)
    try {
      show(await call())
    } catch (e) {
      setError(messageFor(e))
    } finally {
      setBusy(false)
    }
  }

  const onFieldEdit = (field: string, typed: string) => {
    if (!draft || busy) return
    const value = fieldValue(field, typed)
    if (value === null) {
      setError(fieldError(field))
      return
    }
    void run(() => editDraft(draft.draft_id, { field, value }))
  }

  const onSave = async () => {
    if (!draft || savingRef.current) return
    savingRef.current = true
    setSaving(true)
    try {
      onSaved(await commit({ draft_id: draft.draft_id, confirm_text: 'tap:edit', source: 'typed' }))
    } catch (e) {
      setError(messageFor(e))
    } finally {
      savingRef.current = false
      setSaving(false)
    }
  }

  return (
    <Sheet title="Entry badlo" onClose={onClose}>
      <p className="flex items-start gap-2 rounded-xl bg-saffron-50 p-3 text-base text-saffron-900">
        <Icon name="edit" className="mt-0.5 size-5 shrink-0" />
        Je khotu hoy tena par tap karo, sachi vigat lakho, pachhi save karo. Juni entry record ma rehse.
      </p>

      {error && (
        <p role="alert" className="flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 p-3 text-lg text-red-900">
          <Icon name="alert" className="mt-0.5 size-6 shrink-0" />
          {error}
        </p>
      )}
      {info && !error && (
        <p role="status" className="rounded-xl border border-stone-200 bg-white p-3 text-lg">
          {info}
        </p>
      )}
      {candidates.length > 0 && draft && (
        <div className="flex flex-wrap gap-2">
          {candidates.map((c) => (
            <button
              key={c.id}
              type="button"
              disabled={busy}
              onClick={() => void run(() => editDraft(draft.draft_id, { field: 'customer', value: c.id }))}
              className="btn-secondary min-h-12"
            >
              <Icon name="user" className="size-5" />
              {c.name}
            </button>
          ))}
        </div>
      )}
      {askNew && draft && (
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            disabled={busy}
            onClick={() =>
              void run(() =>
                turn({ text: 'haan', draft_id: draft.draft_id, language_hint: replyForm(), source: 'typed', stt_provider: 'typed' }),
              )
            }
            className="btn-primary min-h-12"
          >
            <Icon name="plus" className="size-5" />
            Haan, navo grahak
          </button>
        </div>
      )}

      {!draft && !error && <p className="text-stone-500">Loading…</p>}
      {draft && (
        <ConfirmCard
          draft={draft}
          products={products}
          onSave={() => void onSave()}
          saving={saving}
          saveLabel="Badlav save karo"
          onFieldEdit={onFieldEdit}
          editing={busy}
        />
      )}
      <button type="button" onClick={onClose} className="btn-ghost min-h-12">
        Rehva do
      </button>
    </Sheet>
  )
}
