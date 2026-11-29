import { useEffect, useRef, useState, type FormEvent } from 'react'
import { commit, editDraft, getStatus, transcribe, turn, undo } from '../api/client'
import { messageFor } from '../api/messages'
import type { Candidate, CommitResult, Draft, Language, SttProvider, TurnRequest, TurnResponse } from '../api/types'
import ConfirmCard from '../components/ConfirmCard'
import MicButton, { type MicState } from '../components/MicButton'
import Page from '../components/Page'
import Transcript from '../components/Transcript'
import { paiseFromInput, qtyFromBase } from '../format'
import { productWord, useProducts } from '../hooks/useProducts'
import { useStatus } from '../hooks/useStatus'
import { STT_LABEL } from '../labels'
import { listenOnce, SttError, type Listening } from '../voice/browserStt'
import { isMuted, setMuted, speak, stopSpeaking } from '../voice/browserTts'
import { savedText, undoneText } from '../voice/phrases'
import { canRecord, hasSpeechApi, MicError, startRecording, type RecordingSession } from '../voice/recorder'

export type Lang = 'gu' | 'hi' | 'en'

/** The chip language as BCP 47, for /api/transcribe. */
const SPEECH_LANG: Record<Lang, string> = { gu: 'gu-IN', hi: 'hi-IN', en: 'en-IN' }

/**
 * The chip language as a reply form: the language_hint of /api/turn (B's _language() takes only the four
 * forms) and the language of text the browser speaks itself (C4.2).
 */
const CHIP_FORM: Record<Lang, Language> = { gu: 'gu-Latn', hi: 'hi', en: 'en' }

/** A transcription that failed: an error, a timeout or no text (C3.4). The mic stays ready. */
const NOT_HEARD = 'Awaaj samjayo nahi. Farithi bolo ke lakho.'

/** A short language code that can go into a `lang` attribute, or undefined. */
const langAttr = (code: string | null | undefined) => (code && /^[a-z]{2,3}(-[A-Za-z]{2,4})?$/.test(code) ? code : undefined)

/** The message for each mic problem (C3.2). Each one sends the shopkeeper to the text box. */
const MIC_MESSAGE = {
  denied: 'Mic ni permission nathi. Lakhi ne mokalo.',
  no_mic: 'Mic malyo nahi. Lakhi ne mokalo.',
  unsupported: 'Voice aa browser ma nathi. Lakhi ne mokalo.',
  failed: 'Mic chalu na thayo. Lakhi ne mokalo.',
} as const

/** The message for each browser speech problem (C4.1). `aborted` (a cancel) shows nothing. */
const BROWSER_STT_MESSAGE: Record<string, string | null> = {
  denied: MIC_MESSAGE.denied,
  no_mic: MIC_MESSAGE.no_mic,
  unsupported: MIC_MESSAGE.unsupported,
  no_speech: NOT_HEARD,
  network: 'Browser speech mate internet joie. Lakhi ne mokalo.',
  failed: NOT_HEARD,
  aborted: null,
}

const LANGS: { id: Lang; label: string }[] = [
  { id: 'gu', label: 'ગુજરાતી' },
  { id: 'hi', label: 'हिन्दी' },
  { id: 'en', label: 'English' },
]

type Notice = { kind: 'ok' | 'info' | 'error'; text: string }

/** A question that Person B answers best with a tap: which customer, or a new customer. */
type Choice = { kind: 'choose'; candidates: Candidate[] } | { kind: 'new_customer' }

/** Undo is open for 5 minutes after a save (C4.5). The server checks the same limit (A4.2). */
const UNDO_MS = 5 * 60 * 1000

const NOTICE_STYLE: Record<Notice['kind'], string> = {
  ok: 'border-green-600 bg-green-50 text-green-900',
  info: 'border-stone-300 bg-white text-stone-800',
  error: 'border-red-600 bg-red-50 text-red-900',
}

export default function Bolo() {
  const [lang, setLang] = useState<Lang>('gu')
  const [mic, setMic] = useState<MicState>('idle')
  const [text, setText] = useState('')
  const [transcript, setTranscript] = useState<{ text: string; source: SttProvider | null; lang?: string }>({
    text: '',
    source: null,
  })
  const [draft, setDraft] = useState<Draft | null>(null)
  const [sending, setSending] = useState(false)
  const [saving, setSaving] = useState(false)
  const [notice, setNotice] = useState<Notice | null>(null)
  const [choice, setChoice] = useState<Choice | null>(null)
  const savingRef = useRef(false)
  const inputRef = useRef<HTMLInputElement>(null)
  const { byId: products, reload: reloadProducts } = useProducts()
  const { status } = useStatus()
  const session = useRef<RecordingSession | null>(null)
  const listening = useRef<Listening | null>(null)
  const [muted, setMutedState] = useState(isMuted())
  const [undoOpen, setUndoOpen] = useState(false)
  const [undoing, setUndoing] = useState(false)
  const undoTimer = useRef<number | undefined>(undefined)
  // The language of the last reply, for the text the browser speaks itself.
  const replyLang = useRef<Language | null>(null)

  /** Show the Undo button for 5 minutes from now. */
  const openUndo = () => {
    window.clearTimeout(undoTimer.current)
    setUndoOpen(true)
    undoTimer.current = window.setTimeout(() => setUndoOpen(false), UNDO_MS)
  }
  useEffect(() => () => window.clearTimeout(undoTimer.current), [])

  // Release the mic and stop the voice if the page closes.
  useEffect(
    () => () => {
      session.current?.cancel()
      listening.current?.cancel()
      stopSpeaking()
    },
    [],
  )

  const toggleMute = () => {
    setMuted(!muted)
    setMutedState(!muted)
  }

  // Dev only: ?fixture=1 shows fixture #1 (PLAN.md section 6.2) on the card. Not in the production build.
  // Add &draft_id=<id> to use a draft that is stored in DynamoDB, so Confirm and Save does a real commit.
  useEffect(() => {
    const q = new URLSearchParams(location.search)
    if (import.meta.env.DEV && q.get('fixture') === '1') {
      import('../fixtures/hero_draft.json').then((m) => {
        const fixture = m.default as Draft
        setDraft({ ...fixture, draft_id: q.get('draft_id') ?? fixture.draft_id })
      })
    }
  }, [])

  /** No server speech: focus the text box. C4.1 adds browser speech here. */
  const useTextBox = (message?: string) => {
    if (message) setNotice({ kind: 'error', text: message })
    inputRef.current?.focus()
  }

  /** Mic tap (C3.1). First tap records; second tap stops and sends the audio to /api/transcribe. */
  const onMic = async () => {
    // A mic tap stops the voice at once (C4.2).
    stopSpeaking()
    if (mic === 'thinking') return
    if (mic === 'listening') {
      // Second tap: stop. Browser speech keeps what it heard.
      if (listening.current) listening.current.stop()
      else void finishRecording()
      return
    }
    // No way to take voice at all in this browser.
    if (!canRecord() && !hasSpeechApi()) {
      useTextBox(MIC_MESSAGE.unsupported)
      return
    }
    // A tap before /api/status has loaded reads it now, so an early tap still records.
    const stt = status?.stt.active ?? (await getStatus().then((st) => st.stt.active, () => null))
    if (stt !== 'openai' || !canRecord()) {
      // No server speech (no key): browser speech, else the text box (C4.1).
      if (hasSpeechApi()) void listenInBrowser()
      else useTextBox()
      return
    }
    try {
      session.current = await startRecording(() => void finishRecording())
      setNotice(null)
      setMic('listening')
    } catch (err) {
      useTextBox(MIC_MESSAGE[err instanceof MicError ? err.kind : 'failed'])
    }
  }

  /**
   * Browser speech (C4.1): listen in the chip language, show the text while the shopkeeper speaks, then
   * send the final text to /api/turn as voice from the browser. `prompt` is shown while it listens.
   */
  const listenInBrowser = async (prompt?: string) => {
    if (listening.current) return
    const speechLang = SPEECH_LANG[lang]
    const l = listenOnce(speechLang, (interim) => setTranscript({ text: interim, source: 'browser', lang: speechLang }))
    listening.current = l
    setMic('listening')
    setNotice(prompt ? { kind: 'info', text: prompt } : null)
    try {
      const heard = await l.result
      listening.current = null
      setMic('thinking')
      setNotice(null)
      setTranscript({ text: heard.text, source: 'browser', lang: speechLang })
      await sendTurn({
        text: heard.text,
        language_hint: CHIP_FORM[lang],
        source: 'voice',
        stt_provider: 'browser',
        stt_confidence: heard.confidence,
      })
    } catch (err) {
      const message = BROWSER_STT_MESSAGE[err instanceof SttError ? err.kind : 'failed']
      if (message) useTextBox(message)
      else setNotice(null)
    } finally {
      listening.current = null
      setMic('idle')
    }
  }

  const finishRecording = async () => {
    const s = session.current
    if (!s) return
    session.current = null
    setMic('thinking')
    setNotice({ kind: 'info', text: 'Samjhi rahyo chhu...' })
    let handedToBrowser = false
    try {
      const rec = await s.stop()
      const res = await transcribe(rec.blob, SPEECH_LANG[lang], rec.durationMs)
      if (res.use_browser) {
        // The server could not transcribe (no key, timeout, provider error). The recorded audio cannot go
        // to browser speech, so ask once more and listen in the browser (C4.1); else the text box.
        const noKey = res.reason === 'key_not_set' || !res.reason
        if (hasSpeechApi()) {
          handedToBrowser = true
          void listenInBrowser(noKey ? 'Farithi bolo...' : 'Awaaj samjayo nahi. Farithi bolo...')
        } else if (noKey) {
          setNotice(null)
          useTextBox()
        } else {
          setNotice({ kind: 'error', text: NOT_HEARD })
        }
        return
      }
      if (!res.text?.trim()) {
        setNotice({ kind: 'error', text: NOT_HEARD })
        return
      }
      setTranscript({ text: res.text, source: 'openai', lang: langAttr(res.language) ?? SPEECH_LANG[lang] })
      await sendTurn({
        text: res.text,
        language_hint: CHIP_FORM[lang],
        source: 'voice',
        stt_provider: 'openai',
        stt_confidence: res.confidence ?? null,
        low_confidence_tokens: res.low_confidence_tokens,
      })
    } catch {
      // A network error or a refused upload (audio_too_large). The mic is ready for the next tap.
      setNotice({ kind: 'error', text: NOT_HEARD })
    } finally {
      // Browser speech owns the mic state once it has started.
      if (!handedToBrowser) setMic('idle')
    }
  }

  /**
   * One turn. The open draft goes with it, so "haan" or "na, 850 hata" act on it (B2.6, B3.2).
   * A turn only makes or changes a draft. Only Confirm and Save (or a spoken "haan") saves:
   * a transcript is never sent to /api/commit (C3.4).
   */
  const sendTurn = async (req: Omit<TurnRequest, 'draft_id'>, withDraft = true) => {
    setSending(true)
    try {
      showTurn(await turn({ ...req, draft_id: withDraft ? (draft?.draft_id ?? null) : null }))
    } catch (err) {
      setNotice({ kind: 'error', text: messageFor(err) })
    } finally {
      setSending(false)
    }
  }

  /** Show the answer of POST /api/turn and speak its `say` (C4.2). Person B decides the action. */
  const showTurn = (res: TurnResponse) => {
    void speak(res.say, res.language)
    replyLang.current = res.language
    // Buttons for "which customer?" when there is a draft to put the answer in (the edit route).
    setChoice(
      res.action === 'choose' && res.draft && res.candidates.length
        ? { kind: 'choose', candidates: res.candidates }
        : res.action === 'new_customer' && res.draft
          ? { kind: 'new_customer' }
          : null,
    )
    if (res.error) {
      setNotice({ kind: 'error', text: res.say || res.error.message })
      return
    }
    switch (res.action) {
      case 'confirm':
        setDraft(res.draft ?? null)
        setNotice(null)
        return
      case 'saved':
      case 'cancelled':
      case 'undone':
        setDraft(null)
        setNotice({ kind: res.action === 'saved' ? 'ok' : 'info', text: res.say })
        if (res.action === 'saved') openUndo()
        else setUndoOpen(false)
        if (res.action !== 'cancelled') reloadProducts()
        return
      default:
        // ask, choose, repeat, new_customer, answer, open_field_for_typing: C3.x and B3.x add the flows.
        if (res.draft) setDraft(res.draft)
        setNotice({ kind: 'info', text: res.say })
        if (res.action === 'open_field_for_typing') inputRef.current?.focus()
    }
  }

  const onSend = async (e: FormEvent) => {
    e.preventDefault()
    const typed = text.trim()
    if (!typed || sending) return
    setTranscript({ text: typed, source: 'typed' })
    setText('')
    await sendTurn({ text: typed, language_hint: CHIP_FORM[lang], source: 'typed', stt_provider: 'typed' })
  }

  /** A changed transcript is a new sentence: it gives a new card (C3.4). */
  const onResend = async (changed: string) => {
    setTranscript({ text: changed, source: 'typed' })
    await sendTurn({ text: changed, language_hint: CHIP_FORM[lang], source: 'typed', stt_provider: 'typed' }, false)
  }

  /** Confirm and Save: one tap, one commit. The button stays disabled until the answer arrives. */
  const onSave = async () => {
    if (!draft || savingRef.current) return
    savingRef.current = true
    setSaving(true)
    try {
      const result = await commit({ draft_id: draft.draft_id, confirm_text: 'tap:save', source: 'typed' })
      // Speak the stored result from the response, never the draft (C4.2, PLAN.md section 7).
      const language = draft.language ?? CHIP_FORM[lang]
      const spoken = savedText(result.customer, language)
      setDraft(null)
      setNotice({ kind: 'ok', text: [spoken, ...stockLines(result)].join(' ') })
      void speak(spoken, language)
      replyLang.current = language
      openUndo()
      reloadProducts()
    } catch (err) {
      setNotice({ kind: 'error', text: messageFor(err) })
    } finally {
      savingRef.current = false
      setSaving(false)
    }
  }

  /** Undo (C4.5): a reversing entry for the last save, then the restored balance from the server. */
  const onUndo = async () => {
    if (undoing) return
    stopSpeaking()
    setUndoing(true)
    try {
      const result = await undo({ confirm_text: 'tap:undo', source: 'typed' })
      const language = replyLang.current ?? CHIP_FORM[lang]
      const spoken = undoneText(result.customer, language)
      setUndoOpen(false)
      setNotice({ kind: 'info', text: [spoken, ...stockLines(result)].join(' ') })
      void speak(spoken, language)
      reloadProducts()
    } catch (err) {
      setUndoOpen(false)
      setNotice({ kind: 'error', text: messageFor(err) })
    } finally {
      setUndoing(false)
    }
  }

  /**
   * Tap-to-edit (C3.3): send one field and the value as typed to POST /api/drafts/{id}/edit.
   * The server reads the value and builds the card again; the shopkeeper confirms again.
   */
  const onFieldEdit = async (field: string, typed: string) => {
    if (!draft || sending) return
    // The route takes paise for an amount and a whole count for a quantity (B3.2).
    let value: number | string = typed
    if (field === 'payment.amount_paise') {
      const paise = paiseFromInput(typed)
      if (paise === null) {
        setNotice({ kind: 'error', text: 'Aa rakam samjayi nahi. Fakt aankda lakho, jem ke 850.' })
        return
      }
      value = paise
    } else if (field.endsWith('.qty')) {
      if (!/^\d+$/.test(typed)) {
        setNotice({ kind: 'error', text: 'Fakt aakho aankdo lakho, jem ke 2.' })
        return
      }
      value = Number(typed)
    }
    setSending(true)
    try {
      showTurn(await editDraft(draft.draft_id, { field, value }))
    } catch (err) {
      setNotice({ kind: 'error', text: messageFor(err) })
    } finally {
      setSending(false)
    }
  }

  /** "Which customer?" (C-2): a tap puts that customer id in the draft through the edit route. */
  const onChoose = async (c: Candidate) => {
    if (!draft || sending) return
    setChoice(null)
    setSending(true)
    try {
      showTurn(await editDraft(draft.draft_id, { field: 'customer', value: c.id }))
    } catch (err) {
      setNotice({ kind: 'error', text: messageFor(err) })
    } finally {
      setSending(false)
    }
  }

  /** "Navo customer banavu?": the same "haan" or "na" that the shopkeeper could say (B2.6). */
  const onNewCustomer = async (yes: boolean) => {
    setChoice(null)
    const word = yes ? 'haan' : 'na'
    setTranscript({ text: word, source: 'typed' })
    await sendTurn({ text: word, language_hint: CHIP_FORM[lang], source: 'typed', stt_provider: 'typed' })
  }

  /** Edit: put the original text in the text box to change and send again. Tap a chip for one field. */
  const onEdit = () => {
    if (!draft) return
    setText(draft.raw_text)
    inputRef.current?.focus()
  }

  return (
    <Page title="Bolo">
      <div className="flex items-start justify-between gap-2">
        <p className="text-xl font-semibold text-teal-800">Namaste! Aaj no hisaab sharu kariye?</p>
        <button
          type="button"
          onClick={toggleMute}
          aria-pressed={!muted}
          className="min-h-11 shrink-0 rounded-full border border-stone-300 bg-white px-3 text-sm text-stone-700"
        >
          {muted ? 'Awaaj bandh' : 'Awaaj chalu'}
        </button>
      </div>

      {notice && (
        <div
          role={notice.kind === 'error' ? 'alert' : 'status'}
          className={`flex flex-col gap-2 rounded-xl border-2 p-3 text-lg ${NOTICE_STYLE[notice.kind]}`}
        >
          <p>{notice.text}</p>
          {choice?.kind === 'choose' && (
            <div className="flex flex-wrap gap-2">
              {choice.candidates.map((c) => (
                <button
                  key={c.id}
                  type="button"
                  onClick={() => void onChoose(c)}
                  disabled={sending}
                  className="btn min-h-12 border-2 border-teal-700 bg-white text-teal-800 disabled:opacity-50"
                >
                  {c.name}
                </button>
              ))}
            </div>
          )}
          {choice?.kind === 'new_customer' && (
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => void onNewCustomer(true)}
                disabled={sending}
                className="btn min-h-12 bg-teal-700 text-white disabled:opacity-50"
              >
                Haan, navo grahak
              </button>
              <button
                type="button"
                onClick={() => void onNewCustomer(false)}
                disabled={sending}
                className="btn min-h-12 border-2 border-stone-400 bg-white text-stone-700 disabled:opacity-50"
              >
                Na
              </button>
            </div>
          )}
          {notice.kind === 'ok' && undoOpen && (
            <button
              type="button"
              onClick={onUndo}
              disabled={undoing}
              aria-busy={undoing}
              className="btn min-h-12 self-start border-2 border-green-700 bg-white text-green-800 disabled:opacity-50"
            >
              {undoing ? 'Undo…' : 'Undo'}
            </button>
          )}
        </div>
      )}

      {/* The original text, as typed or as heard, above the card. */}
      <Transcript
        text={transcript.text || draft?.raw_text || ''}
        source={STT_LABEL[transcript.source ?? draft?.stt_provider ?? 'typed']}
        lang={transcript.lang}
        onResend={onResend}
        busy={sending || saving || mic !== 'idle'}
      />
      {draft && (
        <ConfirmCard
          draft={draft}
          products={products}
          onSave={onSave}
          onEdit={onEdit}
          saving={saving}
          onFieldEdit={onFieldEdit}
          editing={sending}
        />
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
          ref={inputRef}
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
          disabled={!text.trim() || sending}
          aria-busy={sending}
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

/** The stock read back after the write: "tel: 18 peti." One line for each product of the entry. */
function stockLines(result: CommitResult): string[] {
  const byId = Object.fromEntries(result.products.map((p) => [p.id, p]))
  return result.products.map((p) => `${productWord(p.id, byId)}: ${qtyFromBase(p.stock_base, p)}.`)
}
