// Browser speech output (C4.2). There is no server voice: the browser speaks each reply with
// speechSynthesis. Gujarati uses a gu-IN voice if the device has one, else hi-IN. Hindi uses hi-IN.
// English uses en-IN, else any English voice.

const MUTE_KEY = 'khata.muted'

let muted = readMuted()
// Each stop starts a new generation. A speak() that waited for the voice list checks it, so a mic tap
// during that wait still wins.
let generation = 0

function readMuted(): boolean {
  try {
    return localStorage.getItem(MUTE_KEY) === '1'
  } catch {
    return false
  }
}

export function isMuted(): boolean {
  return muted
}

export function setMuted(value: boolean) {
  muted = value
  if (value) stopSpeaking()
  try {
    localStorage.setItem(MUTE_KEY, value ? '1' : '0')
  } catch {
    // private window: the choice lasts until the page closes
  }
}

export function canSpeak(): boolean {
  return typeof window !== 'undefined' && 'speechSynthesis' in window && 'SpeechSynthesisUtterance' in window
}

let voicesPromise: Promise<SpeechSynthesisVoice[]> | null = null

/** Chrome fills the voice list late (the voiceschanged event). Wait for it once, at most 1.5 s. */
function loadVoices(): Promise<SpeechSynthesisVoice[]> {
  const now = window.speechSynthesis.getVoices()
  if (now.length) return Promise.resolve(now)
  voicesPromise ??= new Promise((resolve) => {
    const done = () => resolve(window.speechSynthesis.getVoices())
    window.speechSynthesis.addEventListener('voiceschanged', done, { once: true })
    window.setTimeout(done, 1500)
  })
  return voicesPromise
}

const norm = (lang: string) => lang.replace('_', '-').toLowerCase()

/** The voice for a reply language (gu-Latn, gu-Gujr, hi, en), and the BCP 47 tag to speak with. */
export function pickVoice(
  voices: SpeechSynthesisVoice[],
  language: string | null | undefined,
): { voice?: SpeechSynthesisVoice; lang: string } {
  const wanted = language?.startsWith('gu') ? ['gu-IN', 'hi-IN'] : language === 'hi' ? ['hi-IN'] : ['en-IN']
  for (const tag of wanted) {
    const v = voices.find((x) => norm(x.lang) === tag.toLowerCase())
    if (v) return { voice: v, lang: v.lang }
  }
  if (language === 'en') {
    const v = voices.find((x) => norm(x.lang).startsWith('en'))
    if (v) return { voice: v, lang: v.lang }
  }
  // No matching voice: give the browser the tag and let it choose.
  return { lang: wanted[wanted.length - 1] }
}

/**
 * Gujarati script → Devanagari, letter for letter, for a Hindi voice. The two Unicode blocks are parallel
 * (U+0A80 and U+0900, 0x180 apart), so "રમેશભાઈ" becomes "रमेशभाई", which a hi-IN voice can read.
 * A Hindi voice cannot read Gujarati letters, and many devices have no gu-IN voice.
 */
export function gujaratiToDevanagari(text: string): string {
  return text.replace(/[\u0A80-\u0AFF]/g, (c) => String.fromCharCode(c.charCodeAt(0) - 0x180))
}

/** Speak one reply. Stops any reply still speaking. Does nothing when muted or not supported. */
export async function speak(text: string, language: string | null | undefined): Promise<void> {
  if (!text || muted || !canSpeak()) return
  stopSpeaking()
  const mine = generation
  const voices = await loadVoices()
  if (mine !== generation || muted) return // a mic tap or a newer reply came first
  const u = new SpeechSynthesisUtterance(text)
  const { voice, lang } = pickVoice(voices, language)
  if (voice) u.voice = voice
  u.lang = lang
  if (!norm(lang).startsWith('gu')) u.text = gujaratiToDevanagari(text)
  u.rate = 0.95
  window.speechSynthesis.speak(u)
}

/** Stop at once. Every mic tap calls this first. */
export function stopSpeaking() {
  generation += 1
  if (canSpeak()) window.speechSynthesis.cancel()
}
