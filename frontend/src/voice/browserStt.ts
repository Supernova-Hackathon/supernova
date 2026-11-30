// Browser speech input (C4.1): the Web Speech API (webkitSpeechRecognition in Chrome). It is the speech-in
// fallback when there is no OpenAI key, or when /api/transcribe answers `use_browser`.
// Chrome sends this audio to its own speech service: it needs a network but no key. The text box always works.

export type SttResult = {
  text: string
  /** 0 to 1, or null when the browser gives none. */
  confidence: number | null
}

export type SttErrorKind = 'denied' | 'no_mic' | 'no_speech' | 'network' | 'aborted' | 'unsupported' | 'failed'

export class SttError extends Error {
  readonly kind: SttErrorKind

  constructor(kind: SttErrorKind, message: string) {
    super(message)
    this.name = 'SttError'
    this.kind = kind
  }
}

export type Listening = {
  /** The final text. Rejects with SttError. */
  result: Promise<SttResult>
  /** Stop listening and keep what was heard. */
  stop: () => void
  /** Stop listening and drop it. */
  cancel: () => void
}

// The parts of the Web Speech API that this file uses. TypeScript's DOM types do not include it.
type RecognitionAlternative = { transcript: string; confidence: number }
type RecognitionResult = { isFinal: boolean; length: number; [i: number]: RecognitionAlternative }
type RecognitionEvent = { resultIndex: number; results: { length: number; [i: number]: RecognitionResult } }
type Recognition = {
  lang: string
  interimResults: boolean
  continuous: boolean
  maxAlternatives: number
  onresult: ((e: RecognitionEvent) => void) | null
  onerror: ((e: { error: string }) => void) | null
  onend: (() => void) | null
  onstart: (() => void) | null
  onaudiostart: (() => void) | null
  start: () => void
  stop: () => void
  abort: () => void
}
type RecognitionClass = new () => Recognition

function recognitionClass(): RecognitionClass | undefined {
  const w = window as unknown as { SpeechRecognition?: RecognitionClass; webkitSpeechRecognition?: RecognitionClass }
  return w.SpeechRecognition ?? w.webkitSpeechRecognition
}

const ERROR_KIND: Record<string, SttErrorKind> = {
  'not-allowed': 'denied',
  'service-not-allowed': 'denied',
  'audio-capture': 'no_mic',
  'no-speech': 'no_speech',
  network: 'network',
  aborted: 'aborted',
}

/** Stop 2.5 s after the last words, like the recorder's silence rule (voice/silence.ts): a pause to
 * think mid-sentence must not end the sentence. */
export const SPEECH_END_MS = 2500
/** Stop when nothing is heard for 8 s after the engine starts, like the recorder. */
export const NO_SPEECH_MS = 8000
/** The longest listen: one sentence. */
export const MAX_LISTEN_MS = 20_000
/** No start in 10 s (a permission prompt left open, a stuck engine): give up and send to the text box. */
export const START_TIMEOUT_MS = 10_000
/**
 * Add one final segment to the text so far. Desktop Chrome sends each segment once ("Ramesh bhai ne",
 * " 450 cash"). Chrome on Android in continuous mode resends the whole sentence so far in each final
 * result ("Ramesh bhai ne", "Ramesh bhai ne 450 cash"): appending that would repeat the words, so a
 * segment that starts with the text so far replaces it.
 */
export function joinFinal(soFar: string, segment: string): string {
  const prev = soFar.trim()
  const next = segment.trim()
  if (!prev) return segment
  if (!next) return soFar
  if (next.toLowerCase().startsWith(prev.toLowerCase())) return segment // Android: cumulative
  if (prev.toLowerCase().endsWith(next.toLowerCase())) return soFar // the same segment twice
  return soFar + (/\s$/.test(soFar) || /^\s/.test(segment) ? '' : ' ') + segment
}

/** After stop(), wait this long for the engine to end, then abort it. */
const STOP_ABORT_MS = 1500
/** After abort(), wait this long, then end with what was heard. Chrome does not always send `end`. */
const STOP_GIVE_UP_MS = 1000

/**
 * Listen for one sentence in `lang` (gu-IN, hi-IN or en-IN). `onInterim` gets the text so far while the
 * shopkeeper speaks.
 *
 * The listen always ends, even when the browser's engine never sends `end`:
 * - by itself, 2.5 s after the last words, after 8 s with nothing heard, or after 20 s;
 * - on `stop()`, within about 2.5 s, keeping what was heard;
 * - on `cancel()`, at once.
 */
export function listenOnce(lang: string, onInterim: (text: string) => void): Listening {
  const Ctor = recognitionClass()
  if (!Ctor) {
    return {
      result: Promise.reject(new SttError('unsupported', 'No speech recognition in this browser')),
      stop: () => {},
      cancel: () => {},
    }
  }

  const rec = new Ctor()
  rec.lang = lang
  rec.interimResults = true
  // Continuous: with `false`, Chrome ends the recognition at the first pause it hears, so the words
  // after a pause to think ("Ramesh bhai ne… 450 cash") were never recognized. Our own timer
  // (SPEECH_END_MS) ends the sentence; onresult already joins every final segment.
  rec.continuous = true
  rec.maxAlternatives = 1

  let finalText = ''
  let interimText = ''
  let confidenceSum = 0
  let confidenceCount = 0
  let failure: SttError | null = null
  let started = false
  let stopping = false
  let settled = false

  const timers = new Set<number>()
  const later = (ms: number, fn: () => void) => {
    const id = window.setTimeout(() => {
      timers.delete(id)
      fn()
    }, ms)
    timers.add(id)
    return id
  }
  const clear = (id: number | undefined) => {
    if (id === undefined) return
    window.clearTimeout(id)
    timers.delete(id)
  }

  let resolveResult!: (r: SttResult) => void
  let rejectResult!: (e: SttError) => void
  const result = new Promise<SttResult>((resolve, reject) => {
    resolveResult = resolve
    rejectResult = reject
  })

  /** End exactly once: stop every timer, detach the engine and turn it off. */
  const settle = (error: SttError | null) => {
    if (settled) return
    settled = true
    timers.forEach((id) => window.clearTimeout(id))
    timers.clear()
    rec.onresult = rec.onerror = rec.onend = rec.onstart = rec.onaudiostart = null
    try {
      rec.abort()
    } catch {
      // already ended
    }
    if (error) return rejectResult(error)
    // The final text when there is one; after a forced stop, the last words heard so far.
    const text = (finalText || interimText).trim()
    if (!text) return rejectResult(new SttError('no_speech', 'Nothing was heard'))
    resolveResult({ text, confidence: confidenceCount ? confidenceSum / confidenceCount : null })
  }

  /** Ask the engine to finish, then force it if it does not. */
  const stop = () => {
    if (settled || stopping) return
    stopping = true
    try {
      rec.stop()
    } catch {
      // not started: the watchdog below ends it
    }
    later(STOP_ABORT_MS, () => {
      try {
        rec.abort()
      } catch {
        // already ended
      }
      later(STOP_GIVE_UP_MS, () => settle(null))
    })
  }

  let endTimer: number | undefined
  const onStarted = () => {
    if (started) return
    started = true
    later(NO_SPEECH_MS, () => {
      if (!(finalText || interimText).trim()) stop()
    })
  }

  rec.onstart = onStarted
  rec.onaudiostart = onStarted
  rec.onresult = (e) => {
    onStarted()
    let interim = ''
    finalText = ''
    confidenceSum = 0
    confidenceCount = 0
    for (let i = 0; i < e.results.length; i++) {
      const r = e.results[i]
      const alt = r[0]
      if (!alt) continue
      if (r.isFinal) {
        finalText = joinFinal(finalText, alt.transcript)
        // Chrome sometimes reports 0 when it has no confidence: count only real values.
        if (alt.confidence > 0) {
          confidenceSum += alt.confidence
          confidenceCount += 1
        }
      } else {
        interim += alt.transcript
      }
    }
    interimText = (finalText + interim).trim()
    onInterim(interimText)
    // End of speech: no new words for 2.5 s. A noisy shop can keep Chrome's own end-pointing open.
    if (interimText) {
      clear(endTimer)
      endTimer = later(SPEECH_END_MS, stop)
    }
  }
  rec.onerror = (e) => {
    const kind = ERROR_KIND[e.error] ?? 'failed'
    // Our own abort after a stop is not a failure: keep what was heard.
    if (kind === 'aborted' && stopping) return
    failure = new SttError(kind, `Speech recognition error: ${e.error}`)
  }
  rec.onend = () => settle(failure)

  later(MAX_LISTEN_MS, stop)
  later(START_TIMEOUT_MS, () => {
    if (!started) settle(new SttError('denied', 'Speech recognition did not start'))
  })

  try {
    rec.start()
  } catch {
    settle(new SttError('failed', 'Speech recognition did not start'))
  }

  return {
    result,
    stop,
    cancel: () => settle(new SttError('aborted', 'Cancelled')),
  }
}
