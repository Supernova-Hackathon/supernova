import { useEffect, useRef, useState, type FormEvent } from 'react'
import { commit, editDraft, transcribe, turn, undo } from '../api/client'
import { messageFor } from '../api/messages'
import type { Candidate, CommitResult, Draft, SttProvider, TurnRequest, TurnResponse } from '../api/types'
import ConfirmCard from '../components/ConfirmCard'
import Icon from '../components/Icon'
import MicButton, { type MicState } from '../components/MicButton'
import Transcript from '../components/Transcript'
import { paiseFromInput, qtyFromBase } from '../format'
import { productWord, useProducts } from '../hooks/useProducts'
import { useStatus } from '../hooks/useStatus'
import { STT_LABEL } from '../labels'
import { listenOnce, SttError, type Listening } from '../voice/browserStt'
import { isMuted, setMuted, speak, stopSpeaking } from '../voice/browserTts'
import {
  noteDetected,
  onSpeechLangChange,
  replyForm,
  setSpeechLang,
  speechLang,
  SPEECH_LANG_LABEL,
  SPEECH_LANG_NAME,
  SPEECH_LANGS,
  type SpeechLang,
} from '../voice/language'
import { savedText, undoneText } from '../voice/phrases'
import { canRecord, hasSpeechApi, MicError, startRecording, type RecordingSession } from '../voice/recorder'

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

/** Browser speech below this confidence offers the other languages (a mishearing is often the language). */
const LOW_CONFIDENCE = 0.5

/** Sentences to try, in the learned language. A tap puts one in the text box. */
const EXAMPLES: Record<SpeechLang, string[]> = {
  'gu-IN': ['Ramesh bhai ne 450 rupiya aapya', 'Mohan ne 2 box biscuit udhaar', 'Aaj no hisaab bataavo'],
  'hi-IN': ['Ramesh ne 500 rupaye diye', 'Mohan ko 2 packet biscuit udhaar diya', 'Aaj ka hisaab batao'],
  'en-IN': ['Amit paid 1000 cash', 'Ramesh bhai nu ketlu baaki chhe?', 'Aaj no total hisaab'],
}

type Notice = { kind: 'ok' | 'info' | 'error'; text: string; offerLangs?: boolean }

/** A question that Person B answers best with a tap: which customer, or a new customer. */
type Choice = { kind: 'choose'; candidates: Candidate[] } | { kind: 'new_customer' }

/** Undo is open for 5 minutes after a save (C4.5). The server checks the same limit (A4.2). */
const UNDO_MS = 5 * 60 * 1000

const NOTICE_STYLE: Record<Notice['kind'], string> = {
  ok: 'border-green-200 bg-green-50 text-green-900',
  info: 'border-stone-200 bg-white text-stone-800',
  error: 'border-red-200 bg-red-50 text-red-900',
}

const NOTICE_ICON = { ok: 'check', info: 'sparkle', error: 'alert' } as const

const MIC_HINT: Record<MicState, string> = {
  idle: 'Tap karo ane bolo',
  listening: 'Sambhalu chhu… bolo',
  thinking: 'Samjhi rahyo chhu…',
}

const TODAY = new Intl.DateTimeFormat('en-IN', { weekday: 'long', day: 'numeric', month: 'long' })

export default function Bolo() {
  const [lang, setLang] = useState<SpeechLang>(speechLang())
  const [langOpen, setLangOpen] = useState(false)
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
  const { status, reload: reloadStatus } = useStatus()
  const session = useRef<RecordingSession | null>(null)
  const listening = useRef<Listening | null>(null)
  /** True while onMic awaits the status or the mic; a tap then cancels. The token drops a cancelled start. */
  const starting = useRef(false)
  const startToken = useRef(0)
  /** True after the stop tap of a browser listen; one more tap cancels it. */
  const stopAsked = useRef(false)
  const [muted, setMutedState] = useState(isMuted())
  const [undoOpen, setUndoOpen] = useState(false)
  const [undoing, setUndoing] = useState(false)
  const undoTimer = useRef<number | undefined>(undefined)

  // The learned language changes when the server detects a sentence in another language.
  useEffect(() => onSpeechLangChange(setLang), [])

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
      startToken.current += 1 // a start still opening the mic releases it when it arrives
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
  const useTextBox = (message?: string, offerLangs = false) => {
    if (message) setNotice({ kind: 'error', text: message, offerLangs })
    inputRef.current?.focus()
  }

  /**
   * Mic tap (C3.1). First tap starts; second tap stops; a third tap while a stop is still pending cancels.
   * A tap while the mic is still starting (status, permission prompt) cancels that start, so two sessions
   * can never run at once and the mic can never stay red.
   */
  const onMic = async () => {
    // A mic tap stops the voice at once (C4.2).
    stopSpeaking()
    setLangOpen(false)
    if (mic === 'thinking') return
    if (starting.current) {
      // Cancel a start that has not finished: the token makes its awaits drop what they get.
      startToken.current += 1
      starting.current = false
      setMic('idle')
      return
    }
    if (mic === 'listening') {
      const l = listening.current
      if (l) {
        if (stopAsked.current) {
          // The engine did not end after the stop: drop it now.
          l.cancel()
          listening.current = null
          setMic('idle')
        } else {
          stopAsked.current = true
          l.stop()
        }
      } else if (session.current) {
        void finishRecording()
      } else {
        setMic('idle')
      }
      return
    }
    // No way to take voice at all in this browser.
    if (!canRecord() && !hasSpeechApi()) {
      useTextBox(MIC_MESSAGE.unsupported)
      return
    }
    const token = ++startToken.current
    starting.current = true
    setNotice(null)
    setMic('listening') // at once, so the next tap is clearly a stop
    try {
      // A tap before /api/status has loaded reads it now, so an early tap still records. With a key set,
      // a status that says "browser" is read again: OpenAI is skipped only for 30 s after a failure, and
      // server speech is the one that detects the language by itself.
      const cached = status?.stt
      const stale = !cached || (cached.active !== 'openai' && cached.openai === 'key set')
      const stt = stale ? ((await reloadStatus())?.stt.active ?? cached?.active ?? null) : cached.active
      if (token !== startToken.current) return
      if (stt !== 'openai' || !canRecord()) {
        // No server speech (no key): browser speech, else the text box (C4.1).
        starting.current = false
        if (hasSpeechApi()) void listenInBrowser()
        else {
          setMic('idle')
          useTextBox()
        }
        return
      }
      let s: RecordingSession
      try {
        s = await startRecording(() => void finishRecording())
      } catch (err) {
        if (token === startToken.current) {
          setMic('idle')
          useTextBox(MIC_MESSAGE[err instanceof MicError ? err.kind : 'failed'])
        }
        return
      }
      if (token !== startToken.current) {
        s.cancel() // cancelled while the mic was opening: release it at once
        return
      }
      session.current = s
    } finally {
      if (token === startToken.current) starting.current = false
    }
  }

  /**
   * Browser speech (C4.1): listen in the learned language, show the text while the shopkeeper speaks, then
   * send the final text to /api/turn as voice from the browser. `prompt` is shown while it listens.
   * `inLang` listens in another language once (the "try another language" buttons).
   */
  const listenInBrowser = async (prompt?: string, inLang?: SpeechLang) => {
    if (listening.current) return
    stopAsked.current = false
    const heardLang = inLang ?? speechLang()
    const l = listenOnce(heardLang, (interim) => setTranscript({ text: interim, source: 'browser', lang: heardLang }))
    listening.current = l
    setMic('listening')
    setNotice(prompt ? { kind: 'info', text: prompt } : null)
    try {
      const heard = await l.result
      listening.current = null
      setMic('thinking')
      setNotice(null)
      setTranscript({ text: heard.text, source: 'browser', lang: heardLang })
      await sendTurn({
        text: heard.text,
        language_hint: replyForm(),
        source: 'voice',
        stt_provider: 'browser',
        stt_confidence: heard.confidence,
      })
      // A low confidence is often the wrong language: offer the others, without asking first.
      if (heard.confidence !== null && heard.confidence < LOW_CONFIDENCE) {
        setNotice((n) => (n?.kind === 'ok' ? n : { kind: n?.kind ?? 'info', text: n?.text ?? 'Barabar samjayu?', offerLangs: true }))
      }
    } catch (err) {
      const kind = err instanceof SttError ? err.kind : 'failed'
      const message = BROWSER_STT_MESSAGE[kind]
      if (message) useTextBox(message, kind === 'no_speech' || kind === 'failed')
      else setNotice(null)
    } finally {
      // Only the listen that is still current resets the mic (a cancelled one was already dropped).
      if (listening.current === l) listening.current = null
      stopAsked.current = false
      setMic((m) => (listening.current || session.current ? m : 'idle'))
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
      // No language hint: the server's speech model detects the language itself.
      const res = await transcribe(rec.blob, undefined, rec.durationMs)
      if (res.use_browser) {
        // The server could not transcribe (no key, timeout, provider error). The recorded audio cannot go
        // to browser speech, so ask once more and listen in the browser (C4.1); else the text box.
        const noKey = res.reason === 'key_not_set' || !res.reason
        void reloadStatus() // the language line under the mic shows the speech that now listens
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
      setTranscript({ text: res.text, source: 'openai', lang: langAttr(res.language) })
      await sendTurn({
        text: res.text,
        language_hint: replyForm(),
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
    // The server detected the language of the sentence: the mic listens in it next time.
    noteDetected(res.language)
    void speak(res.say, res.language)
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
    await sendTurn({ text: typed, language_hint: replyForm(), source: 'typed', stt_provider: 'typed' })
  }

  /** A changed transcript is a new sentence: it gives a new card (C3.4). */
  const onResend = async (changed: string) => {
    setTranscript({ text: changed, source: 'typed' })
    await sendTurn({ text: changed, language_hint: replyForm(), source: 'typed', stt_provider: 'typed' }, false)
  }

  /** Confirm and Save: one tap, one commit. The button stays disabled until the answer arrives. */
  const onSave = async () => {
    if (!draft || savingRef.current) return
    savingRef.current = true
    setSaving(true)
    try {
      const result = await commit({ draft_id: draft.draft_id, confirm_text: 'tap:save', source: 'typed' })
      // Speak the stored result from the response, never the draft (C4.2, PLAN.md section 7).
      const language = draft.language ?? replyForm()
      const spoken = savedText(result.customer, language)
      setDraft(null)
      setNotice({ kind: 'ok', text: [spoken, ...stockLines(result)].join(' ') })
      void speak(spoken, language)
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
      const language = replyForm()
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
    const value = fieldValue(field, typed)
    if (value === null) {
      setNotice({ kind: 'error', text: fieldError(field) })
      return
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
    await sendTurn({ text: word, language_hint: replyForm(), source: 'typed', stt_provider: 'typed' })
  }

  /** Edit: put the original text in the text box to change and send again. Tap a chip for one field. */
  const onEdit = () => {
    if (!draft) return
    setText(draft.raw_text)
    inputRef.current?.focus()
  }

  /** The optional language switch: set the learned language, and listen again in it after a miss. */
  const pickLang = (l: SpeechLang, listenNow: boolean) => {
    setSpeechLang(l)
    setLangOpen(false)
    if (listenNow && hasSpeechApi() && mic === 'idle') void listenInBrowser(undefined, l)
    else setNotice(null)
  }

  const serverSpeech = status?.stt.active === 'openai'
  const busy = sending || saving || mic !== 'idle'
  const hasCard = !!draft

  return (
    <section className="mx-auto flex w-full max-w-xl flex-col gap-4 px-4 pb-6 pt-4">
      {/* The greeting band. */}
      <header className="relative overflow-hidden rounded-3xl bg-gradient-to-br from-brand-700 via-brand-700 to-brand-600 px-5 pb-5 pt-4 text-white shadow-lift">
        <span aria-hidden="true" className="absolute -right-10 -top-12 size-40 rounded-full bg-white/10" />
        <span aria-hidden="true" className="absolute -bottom-16 right-16 size-32 rounded-full bg-saffron-400/20" />
        <div className="relative flex items-start justify-between gap-3">
          <div>
            <p className="text-base text-brand-100">{TODAY.format(new Date())}</p>
            <h1 className="text-[1.65rem] font-extrabold leading-tight">Namaste!</h1>
            <p className="mt-1 text-lg text-brand-50">Bolo, ane hisaab lakhai jase.</p>
          </div>
          <button
            type="button"
            onClick={toggleMute}
            aria-pressed={!muted}
            aria-label={muted ? 'Awaaj bandh — chalu karo' : 'Awaaj chalu — bandh karo'}
            className="flex size-12 shrink-0 items-center justify-center rounded-full bg-white/15 text-white ring-1 ring-white/30 transition hover:bg-white/25 active:scale-95"
          >
            <Icon name={muted ? 'speaker-off' : 'speaker'} />
          </button>
        </div>
      </header>

      {/* The mic: the main thing on the screen. It gets smaller while a card waits for a decision. */}
      <div className={`flex flex-col items-center ${hasCard ? 'order-3 gap-2 pt-1' : 'gap-4 pt-6'}`}>
        <MicButton state={mic} onPress={onMic} compact={hasCard} />
        <p aria-live="polite" className={`font-bold ${hasCard ? 'text-lg' : 'text-xl'} ${mic === 'listening' ? 'text-red-700' : 'text-stone-800'}`}>
          {MIC_HINT[mic]}
        </p>
        <LanguagePill
          serverSpeech={serverSpeech}
          lang={lang}
          open={langOpen}
          onToggle={() => setLangOpen((o) => !o)}
          onPick={(l) => pickLang(l, false)}
        />
      </div>

      {notice && (
        <div
          role={notice.kind === 'error' ? 'alert' : 'status'}
          className={`order-1 flex animate-pop-in flex-col gap-3 rounded-2xl border p-4 text-lg shadow-card ${NOTICE_STYLE[notice.kind]}`}
        >
          <p className="flex items-start gap-2">
            <Icon name={NOTICE_ICON[notice.kind]} className="mt-0.5 size-6 shrink-0" />
            <span>{notice.text}</span>
          </p>
          {notice.offerLangs && !serverSpeech && hasSpeechApi() && (
            <div className="flex flex-col gap-2">
              <p className="text-base text-stone-600">Bija bhasha ma farithi bolo:</p>
              <div className="flex flex-wrap gap-2">
                {SPEECH_LANGS.filter((l) => l !== lang).map((l) => (
                  <button key={l} type="button" onClick={() => pickLang(l, true)} className="chip-off">
                    <Icon name="mic" className="size-5" />
                    {SPEECH_LANG_LABEL[l]}
                  </button>
                ))}
              </div>
            </div>
          )}
          {choice?.kind === 'choose' && (
            <div className="flex flex-wrap gap-2">
              {choice.candidates.map((c) => (
                <button
                  key={c.id}
                  type="button"
                  onClick={() => void onChoose(c)}
                  disabled={sending}
                  className="btn-secondary min-h-12"
                >
                  <Icon name="user" className="size-5" />
                  {c.name}
                </button>
              ))}
            </div>
          )}
          {choice?.kind === 'new_customer' && (
            <div className="flex flex-wrap gap-2">
              <button type="button" onClick={() => void onNewCustomer(true)} disabled={sending} className="btn-primary min-h-12">
                <Icon name="plus" className="size-5" />
                Haan, navo grahak
              </button>
              <button type="button" onClick={() => void onNewCustomer(false)} disabled={sending} className="btn-ghost min-h-12">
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
              <Icon name="undo" className="size-5" />
              {undoing ? 'Undo…' : 'Undo'}
            </button>
          )}
        </div>
      )}

      {/* The original text, as typed or as heard, above the card. */}
      {(transcript.text || draft?.raw_text) && (
        <div className="order-2">
          <Transcript
            text={transcript.text || draft?.raw_text || ''}
            source={STT_LABEL[transcript.source ?? draft?.stt_provider ?? 'typed']}
            lang={transcript.lang}
            onResend={onResend}
            busy={busy}
          />
        </div>
      )}
      {draft && (
        <div className="order-2 animate-pop-in">
          <ConfirmCard
            draft={draft}
            products={products}
            onSave={onSave}
            onEdit={onEdit}
            saving={saving}
            onFieldEdit={onFieldEdit}
            editing={sending}
          />
        </div>
      )}

      {/* Ideas to try, while nothing else is on the screen. */}
      {!hasCard && !transcript.text && (
        <div className="order-4 flex flex-col gap-2">
          <p className="section-title text-center">Aavu kaik bolo</p>
          <div className="flex flex-wrap justify-center gap-2">
            {EXAMPLES[lang].map((ex) => (
              <button
                key={ex}
                type="button"
                onClick={() => {
                  setText(ex)
                  inputRef.current?.focus()
                }}
                className="rounded-full border border-saffron-200 bg-saffron-50 px-4 py-2 text-base text-saffron-900 transition hover:bg-saffron-100 active:scale-[0.98]"
              >
                “{ex}”
              </button>
            ))}
          </div>
        </div>
      )}

      {/* The text box is the fallback when speech fails. It is always visible (C1.4). */}
      <form onSubmit={onSend} className="order-5 flex flex-col gap-1.5 pt-2">
        <label htmlFor="bolo-text" className="flex items-center gap-1.5 text-base font-semibold text-stone-600">
          <Icon name="keyboard" className="size-5" />
          Athva lakhi ne mokalo
        </label>
        <div className="flex gap-2">
          <input
            id="bolo-text"
            ref={inputRef}
            type="text"
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder="Ramesh bhai ne 450 rupiya…"
            autoComplete="off"
            enterKeyHint="send"
            className="field"
          />
          <button
            type="submit"
            disabled={!text.trim() || sending}
            aria-busy={sending}
            aria-label="Send"
            className="btn-primary min-h-14 shrink-0 px-4"
          >
            <Icon name="send" />
          </button>
        </div>
      </form>
    </section>
  )
}

/**
 * The language line under the mic. Any language works: with server speech (OpenAI) the speech model
 * detects it. Browser speech must be given one language before it listens, so it follows the language
 * the server read in the last sentence; the small switch is there if it mishears, never required.
 */
function LanguagePill({
  serverSpeech,
  lang,
  open,
  onToggle,
  onPick,
}: {
  serverSpeech: boolean
  lang: SpeechLang
  open: boolean
  onToggle: () => void
  onPick: (l: SpeechLang) => void
}) {
  if (serverSpeech) {
    return (
      <p className="flex items-center gap-1.5 text-base text-stone-500">
        <Icon name="globe" className="size-5" />
        Gujarati, Hindi ke English — koi pan bhasha ma bolo
      </p>
    )
  }
  return (
    <div className="flex flex-col items-center gap-2">
      <p className="flex items-center gap-1.5 text-base text-stone-500">
        <Icon name="globe" className="size-5" />
        Koi pan bhasha ma bolo — mic jaate samjhi leshe
      </p>
      <button
        type="button"
        onClick={onToggle}
        aria-expanded={open}
        className="flex min-h-11 items-center gap-1.5 rounded-full px-3 text-base text-stone-500 transition hover:bg-stone-100"
      >
        <span className="sr-only">Mic hamna aa bhasha ma sambhale chhe: </span>
        <span>
          Mic: {SPEECH_LANG_NAME[lang]} · <span className="font-semibold text-brand-800">badlo</span>
        </span>
      </button>
      {open && (
        <div role="radiogroup" aria-label="Bhasha" className="flex animate-fade-in flex-wrap justify-center gap-2">
          {SPEECH_LANGS.map((l) => (
            <button
              key={l}
              type="button"
              role="radio"
              aria-checked={l === lang}
              onClick={() => onPick(l)}
              className={l === lang ? 'chip-on' : 'chip-off'}
            >
              {SPEECH_LANG_LABEL[l]}
            </button>
          ))}
        </div>
      )}
    </div>
  )
}

/** The value of a tap-to-edit field: paise for an amount, a whole count for a quantity (B3.2), else text. */
export function fieldValue(field: string, typed: string): number | string | null {
  if (field === 'payment.amount_paise' || field.endsWith('.amount_paise')) return paiseFromInput(typed)
  if (field.endsWith('.qty')) return /^\d+$/.test(typed) ? Number(typed) : null
  return typed
}

export function fieldError(field: string): string {
  return field.endsWith('.qty') ? 'Fakt aakho aankdo lakho, jem ke 2.' : 'Aa rakam samjayi nahi. Fakt aankda lakho, jem ke 850.'
}

/** The stock read back after the write: "tel: 18 peti." One line for each product of the entry. */
function stockLines(result: CommitResult): string[] {
  const byId = Object.fromEntries(result.products.map((p) => [p.id, p]))
  return result.products.map((p) => `${productWord(p.id, byId)}: ${qtyFromBase(p.stock_base, p)}.`)
}
