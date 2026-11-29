import { useEffect, useState, type FormEvent } from 'react'

type Props = {
  text: string
  /** Where the text came from: "OpenAI transcription", "Browser speech" or "Typed" (C3.4). */
  source?: string
  /** The language of the text, for example "gu" or "hi-IN". Lets the browser shape the script correctly. */
  lang?: string
  /** Send a changed text as a new sentence. When set, the transcript shows a Badlo (change) button. */
  onResend?: (text: string) => void
  /** True while a turn is on its way. */
  busy?: boolean
}

/**
 * The last thing the shopkeeper said or typed, exactly as received, in its own script (C3.4).
 * A wrong word can be changed here and sent again. Sending only makes a new card: it never saves.
 */
export default function Transcript({ text, source, lang, onResend, busy = false }: Props) {
  const [editing, setEditing] = useState(false)
  const [value, setValue] = useState(text)

  // A new transcript closes the editor.
  useEffect(() => {
    setEditing(false)
    setValue(text)
  }, [text])

  const onSubmit = (e: FormEvent) => {
    e.preventDefault()
    const changed = value.trim()
    if (!changed || !onResend) return
    setEditing(false)
    onResend(changed)
  }

  if (!text) {
    return (
      <div className="min-h-16 rounded-xl border border-stone-200 bg-white p-3">
        <p className="text-stone-400">Mic dabavo ane bolo, athva niche lakho.</p>
      </div>
    )
  }

  return (
    <div aria-live="polite" className="rounded-xl border border-stone-200 bg-white p-3">
      {source && <p className="text-sm text-stone-500">{source}</p>}
      {editing ? (
        <form onSubmit={onSubmit} className="mt-1 flex flex-col gap-2">
          <label htmlFor="transcript-edit" className="sr-only">
            Change the sentence
          </label>
          <textarea
            id="transcript-edit"
            lang={lang}
            value={value}
            onChange={(e) => setValue(e.target.value)}
            rows={3}
            autoFocus
            className="w-full rounded-lg border border-stone-300 p-2 text-lg"
          />
          <div className="flex gap-2">
            <button
              type="submit"
              disabled={busy || !value.trim()}
              className="btn min-h-12 flex-1 bg-teal-700 text-white disabled:bg-stone-300"
            >
              Farithi mokalo
            </button>
            <button
              type="button"
              onClick={() => {
                setEditing(false)
                setValue(text)
              }}
              className="btn min-h-12 border border-stone-300 bg-white text-stone-700"
            >
              Rehva do
            </button>
          </div>
        </form>
      ) : (
        <div className="flex items-start justify-between gap-2">
          <p lang={lang} className="text-lg">
            “{text}”
          </p>
          {onResend && (
            <button
              type="button"
              onClick={() => setEditing(true)}
              disabled={busy}
              className="min-h-11 shrink-0 rounded-lg border border-teal-700 px-3 text-base font-semibold text-teal-800 disabled:opacity-50"
            >
              Badlo
            </button>
          )}
        </div>
      )}
    </div>
  )
}
