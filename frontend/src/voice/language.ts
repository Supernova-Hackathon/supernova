// Automatic language (no picker). The server works out the language of every sentence
// (normalize.detect_language) and answers in it. OpenAI speech-to-text detects the language itself.
// Only browser speech must be told a language before it listens, so it follows the language of the
// last full sentence the server read. A learned language is kept on this device.

import type { Language } from '../api/types'

export type SpeechLang = 'gu-IN' | 'hi-IN' | 'en-IN'

const KEY = 'khata.lang'

/** The reply form of each speech language, for language_hint and for text the browser speaks. */
const FORM: Record<SpeechLang, Language> = { 'gu-IN': 'gu-Latn', 'hi-IN': 'hi', 'en-IN': 'en' }

export const SPEECH_LANG_LABEL: Record<SpeechLang, string> = {
  'gu-IN': 'ગુજરાતી',
  'hi-IN': 'हिन्दी',
  'en-IN': 'English',
}

/** A short name of each language, written in Gujarati-Latin like the rest of the app. */
export const SPEECH_LANG_NAME: Record<SpeechLang, string> = {
  'gu-IN': 'Gujarati',
  'hi-IN': 'Hindi',
  'en-IN': 'English',
}

export const SPEECH_LANGS: SpeechLang[] = ['gu-IN', 'hi-IN', 'en-IN']

const isSpeechLang = (v: unknown): v is SpeechLang => typeof v === 'string' && v in FORM

/** The device's own language when it is one of ours, else Gujarati (the shop's default). */
function deviceLang(): SpeechLang {
  try {
    for (const l of navigator.languages ?? [navigator.language]) {
      const code = l.toLowerCase()
      if (code.startsWith('gu')) return 'gu-IN'
      if (code.startsWith('hi')) return 'hi-IN'
    }
  } catch {
    // no navigator in this context
  }
  return 'gu-IN'
}

function read(): SpeechLang {
  try {
    const v = localStorage.getItem(KEY)
    if (isSpeechLang(v)) return v
  } catch {
    // private window or blocked storage
  }
  return deviceLang()
}

let current: SpeechLang = read()
const listeners = new Set<(l: SpeechLang) => void>()

/** The language browser speech listens in now. */
export function speechLang(): SpeechLang {
  return current
}

/** The reply form of the learned language: the language_hint of /api/turn and the TTS fallback. */
export function replyForm(): Language {
  return FORM[current]
}

/** Set the learned language (from a detected reply, or the optional switch). */
export function setSpeechLang(lang: SpeechLang) {
  if (lang === current) return
  current = lang
  try {
    localStorage.setItem(KEY, lang)
  } catch {
    // the choice lasts until the page closes
  }
  listeners.forEach((fn) => fn(lang))
}

/** The speech language of a reply language: gu-Gujr / gu-Latn → gu-IN, hi → hi-IN, en → en-IN. */
export function speechLangOf(language: string | null | undefined): SpeechLang | null {
  if (!language) return null
  if (language.startsWith('gu')) return 'gu-IN'
  if (language.startsWith('hi')) return 'hi-IN'
  if (language.startsWith('en')) return 'en-IN'
  return null
}

/** Learn from the language the server detected in a sentence. */
export function noteDetected(language: string | null | undefined) {
  const l = speechLangOf(language)
  if (l) setSpeechLang(l)
}

/** Subscribe to changes. Returns the unsubscribe function. */
export function onSpeechLangChange(fn: (l: SpeechLang) => void): () => void {
  listeners.add(fn)
  return () => listeners.delete(fn)
}
