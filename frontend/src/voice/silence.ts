// Stop a recording after 2.5 seconds of silence. An AnalyserNode reads the mic level.
//
// 2.5 s, not the 1.5 s of C3.2: a shopkeeper pauses mid-sentence to think or to look at the goods
// ("Ramesh bhai ne… 450… cash"). At 1.5 s the recording ended in that pause and the rest of the
// sentence was never sent, so words went missing. A tap on the mic still stops at once.
//
// The room level (a fan, the street) is the lowest level of the last 2 seconds. Speech always has short
// gaps between syllables, so this works even when the shopkeeper starts to talk at the tap; a fan has no
// gaps, so it becomes the room level. Speech is a level well above the room level.
// The watch fires `onSilence` once:
// - 2.5 s after the last speech, when speech was heard, or
// - after 8 s with no speech at all, so a noisy shop can never keep the mic open.

export type SilenceWatch = { stop: () => void }

type Options = {
  silenceMs?: number
  noSpeechMs?: number
  roomWindowMs?: number
}

const TICK_MS = 100
const MIN_SPEECH_RMS = 0.015 // the lowest level that counts as speech, on a 0..1 scale
const ROOM_FACTOR = 3 // speech is this many times louder than the room

type AudioContextClass = typeof AudioContext

function audioContextClass(): AudioContextClass | undefined {
  const w = window as unknown as { AudioContext?: AudioContextClass; webkitAudioContext?: AudioContextClass }
  return w.AudioContext ?? w.webkitAudioContext
}

/** Watch the level of `stream`. Returns null if the browser has no Web Audio; the 30 s limit still applies. */
export function watchSilence(stream: MediaStream, onSilence: () => void, opts: Options = {}): SilenceWatch | null {
  const { silenceMs = 2500, noSpeechMs = 8000, roomWindowMs = 2000 } = opts
  const Ctx = audioContextClass()
  if (!Ctx) return null

  let ctx: AudioContext
  let source: MediaStreamAudioSourceNode
  let analyser: AnalyserNode
  try {
    ctx = new Ctx()
    source = ctx.createMediaStreamSource(stream)
    analyser = ctx.createAnalyser()
    analyser.fftSize = 2048
    source.connect(analyser)
  } catch {
    return null
  }

  const buf = new Float32Array(analyser.fftSize)
  const started = performance.now()
  const windowTicks = Math.max(3, Math.round(roomWindowMs / TICK_MS))
  const recent: number[] = []
  let heardSpeech = false
  let lastSpeech = started
  let fired = false

  const level = () => {
    analyser.getFloatTimeDomainData(buf)
    let sum = 0
    for (let i = 0; i < buf.length; i++) sum += buf[i] * buf[i]
    return Math.sqrt(sum / buf.length)
  }

  const timer = window.setInterval(() => {
    const now = performance.now()
    const rms = level()
    recent.push(rms)
    if (recent.length > windowTicks) recent.shift()
    if (recent.length < 3) return // too little to know the room yet
    const threshold = Math.max(MIN_SPEECH_RMS, Math.min(...recent) * ROOM_FACTOR)
    if (rms > threshold) {
      heardSpeech = true
      lastSpeech = now
    }
    const quietFor = now - lastSpeech
    if ((heardSpeech && quietFor >= silenceMs) || (!heardSpeech && now - started >= noSpeechMs)) {
      fire()
    }
  }, TICK_MS)

  function fire() {
    if (fired) return
    fired = true
    stop()
    onSilence()
  }

  function stop() {
    window.clearInterval(timer)
    try {
      source.disconnect()
    } catch {
      // already disconnected
    }
    if (ctx.state !== 'closed') void ctx.close()
  }

  return { stop }
}
