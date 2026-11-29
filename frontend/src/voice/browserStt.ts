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

/**
 * Listen for one sentence in `lang` (gu-IN, hi-IN or en-IN). `onInterim` gets the text so far while the
 * shopkeeper speaks. Chrome ends by itself after a pause.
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
  rec.continuous = false
  rec.maxAlternatives = 1

  let finalText = ''
  let confidenceSum = 0
  let confidenceCount = 0
  let failure: SttError | null = null

  const result = new Promise<SttResult>((resolve, reject) => {
    rec.onresult = (e) => {
      let interim = ''
      finalText = ''
      confidenceSum = 0
      confidenceCount = 0
      for (let i = 0; i < e.results.length; i++) {
        const r = e.results[i]
        const alt = r[0]
        if (!alt) continue
        if (r.isFinal) {
          finalText += alt.transcript
          // Chrome sometimes reports 0 when it has no confidence: count only real values.
          if (alt.confidence > 0) {
            confidenceSum += alt.confidence
            confidenceCount += 1
          }
        } else {
          interim += alt.transcript
        }
      }
      onInterim((finalText + interim).trim())
    }
    rec.onerror = (e) => {
      const kind = ERROR_KIND[e.error] ?? 'failed'
      failure = new SttError(kind, `Speech recognition error: ${e.error}`)
    }
    rec.onend = () => {
      if (failure) return reject(failure)
      const text = finalText.trim()
      if (!text) return reject(new SttError('no_speech', 'Nothing was heard'))
      resolve({ text, confidence: confidenceCount ? confidenceSum / confidenceCount : null })
    }
  })

  try {
    rec.start()
  } catch {
    return {
      result: Promise.reject(new SttError('failed', 'Speech recognition did not start')),
      stop: () => {},
      cancel: () => {},
    }
  }

  return {
    result,
    stop: () => rec.stop(),
    cancel: () => {
      failure = new SttError('aborted', 'Cancelled')
      rec.abort()
    },
  }
}
