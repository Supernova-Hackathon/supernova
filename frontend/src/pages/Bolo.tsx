import { useEffect, useState, type FormEvent } from 'react'
import type { Draft } from '../api/types'
import ConfirmCard from '../components/ConfirmCard'
import MicButton, { type MicState } from '../components/MicButton'
import Page from '../components/Page'
import Transcript from '../components/Transcript'
import { useProducts } from '../hooks/useProducts'

export type Lang = 'gu' | 'hi' | 'en'

const LANGS: { id: Lang; label: string }[] = [
  { id: 'gu', label: 'ગુજરાતી' },
  { id: 'hi', label: 'हिन्दी' },
  { id: 'en', label: 'English' },
]

export default function Bolo() {
  const [lang, setLang] = useState<Lang>('gu')
  const [mic, setMic] = useState<MicState>('idle')
  const [text, setText] = useState('')
  const [transcript, setTranscript] = useState({ text: '', source: '' })
  const [draft, setDraft] = useState<Draft | null>(null)
  const { byId: products } = useProducts()

  // Dev only: ?fixture=1 shows fixture #1 (PLAN.md section 6.2) on the card. Not in the production build.
  useEffect(() => {
    if (import.meta.env.DEV && new URLSearchParams(location.search).get('fixture') === '1') {
      import('../fixtures/hero_draft.json').then((m) => setDraft(m.default as Draft))
    }
  }, [])

  // C3.1 replaces this toggle with the recorder.
  const onMic = () => setMic((m) => (m === 'idle' ? 'listening' : 'idle'))

  // C2.x sends the text to /api/turn with language_hint = lang.
  const onSend = (e: FormEvent) => {
    e.preventDefault()
    const typed = text.trim()
    if (!typed) return
    setTranscript({ text: typed, source: 'Typed' })
    setText('')
  }

  return (
    <Page title="Bolo">
      <p className="text-xl font-semibold text-teal-800">Namaste! Aaj no hisaab sharu kariye?</p>

      {draft ? (
        <ConfirmCard draft={draft} products={products} />
      ) : (
        <Transcript text={transcript.text} source={transcript.source} />
      )}

      <div className="flex justify-center py-4">
        <MicButton state={mic} onPress={onMic} />
      </div>

      {/* The text box is the fallback when speech fails. It is always visible (C1.4). */}
      <form onSubmit={onSend} className="flex gap-2">
        <label htmlFor="bolo-text" className="sr-only">
          Type the entry
        </label>
        <input
          id="bolo-text"
          type="text"
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="Ramesh bhai ne 450 rupiya…"
          autoComplete="off"
          enterKeyHint="send"
          className="min-h-14 min-w-0 flex-1 rounded-xl border border-stone-300 bg-white px-3 text-lg"
        />
        <button
          type="submit"
          disabled={!text.trim()}
          className="btn min-h-14 bg-teal-700 text-white disabled:bg-stone-300"
        >
          Send
        </button>
      </form>

      <div role="radiogroup" aria-label="Language" className="flex flex-wrap justify-center gap-2">
        {LANGS.map((l) => (
          <button
            key={l.id}
            type="button"
            role="radio"
            aria-checked={lang === l.id}
            onClick={() => setLang(l.id)}
            className={`min-h-12 rounded-full border px-4 text-lg ${
              lang === l.id ? 'border-teal-700 bg-teal-700 text-white' : 'border-stone-300 bg-white text-stone-700'
            }`}
          >
            {l.label}
          </button>
        ))}
      </div>
    </Page>
  )
}
