import { watchSilence } from './silence'

// Record one sentence from the mic with MediaRecorder (C3.1). The audio goes only to our backend
// (POST /api/transcribe). The browser never calls OpenAI and never holds a key.

export type Recording = {
  blob: Blob
  mimeType: string
  durationMs: number
}

export type RecordingSession = {
  /** Stop and return the audio. Releases the mic. */
  stop: () => Promise<Recording>
  /** Stop and drop the audio. Releases the mic. Safe to call more than once. */
  cancel: () => void
}

export type MicErrorKind = 'denied' | 'no_mic' | 'unsupported' | 'failed'

export class MicError extends Error {
  readonly kind: MicErrorKind

  constructor(kind: MicErrorKind, message: string) {
    super(message)
    this.name = 'MicError'
    this.kind = kind
  }
}

/** The longest wait for MediaRecorder's stop event after a stop. */
const STOP_WAIT_MS = 2000

/** The longest recording. One sentence is enough (C3.1). */
export const MAX_RECORDING_MS = 30_000

const PREFERRED_TYPES = ['audio/webm;codecs=opus', 'audio/mp4']

/** `audio/webm;codecs=opus` if the browser can record it, else `audio/mp4`, else the browser default. */
export function pickMimeType(): string | undefined {
  if (typeof MediaRecorder === 'undefined' || typeof MediaRecorder.isTypeSupported !== 'function') return undefined
  return PREFERRED_TYPES.find((t) => MediaRecorder.isTypeSupported(t))
}

/** True if this browser can record audio with MediaRecorder. Needs a secure page (https or localhost). */
export function canRecord(): boolean {
  return typeof MediaRecorder !== 'undefined' && !!navigator.mediaDevices?.getUserMedia
}

/** True if this browser has the Web Speech recognition API (browser speech, C4.1). */
export function hasSpeechApi(): boolean {
  return 'SpeechRecognition' in window || 'webkitSpeechRecognition' in window
}

function toMicError(e: unknown): MicError {
  const name = e instanceof DOMException ? e.name : ''
  if (name === 'NotAllowedError' || name === 'SecurityError') return new MicError('denied', 'Mic permission denied')
  if (name === 'NotFoundError' || name === 'OverconstrainedError') return new MicError('no_mic', 'No mic found')
  return new MicError('failed', e instanceof Error ? e.message : 'Mic failed')
}

/** Stop every track, so the browser turns off its mic indicator. */
export function releaseStream(stream: MediaStream | null | undefined) {
  stream?.getTracks().forEach((t) => t.stop())
}

/**
 * Open the mic and start recording. `onAutoStop` runs when the recording must end on its own:
 * 2.5 s of silence after speech (voice/silence.ts) or the 30-second limit. The caller then calls `stop()` as usual.
 */
export async function startRecording(onAutoStop: () => void, maxMs = MAX_RECORDING_MS): Promise<RecordingSession> {
  if (!canRecord()) throw new MicError('unsupported', 'MediaRecorder is not available')

  let stream: MediaStream
  try {
    // Raw speech for the recognizer, not call audio. The browser's call processing (noise suppression,
    // echo cancellation) is tuned for a person listening: it cuts quiet consonants, word endings and
    // the start of words after a pause, and it smears speech under a fan or a TV. The speech model is
    // trained on noisy audio and does better with the real sound. Nothing plays while the mic records
    // (a mic tap stops the voice first), so there is no echo to cancel. Gain control stays on, so a
    // shopkeeper a metre from the phone is still loud enough.
    stream = await navigator.mediaDevices.getUserMedia({
      audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: true, channelCount: 1 },
    })
  } catch (e) {
    throw toMicError(e)
  }

  const mimeType = pickMimeType()
  let rec: MediaRecorder
  try {
    rec = new MediaRecorder(stream, mimeType ? { mimeType } : undefined)
  } catch (e) {
    releaseStream(stream)
    throw toMicError(e)
  }

  const chunks: Blob[] = []
  rec.addEventListener('dataavailable', (ev) => {
    if (ev.data.size > 0) chunks.push(ev.data)
  })
  const stopped = new Promise<void>((resolve) => rec.addEventListener('stop', () => resolve(), { once: true }))

  const startedAt = performance.now()
  try {
    rec.start(250) // a chunk every 250 ms, so a stop never loses the last words
  } catch (e) {
    releaseStream(stream)
    throw toMicError(e)
  }
  const limit = window.setTimeout(onAutoStop, maxMs)
  const silence = watchSilence(stream, onAutoStop)

  let done = false
  const finish = () => {
    done = true
    window.clearTimeout(limit)
    silence?.stop()
    if (rec.state !== 'inactive') rec.stop()
  }

  return {
    async stop() {
      if (!done) finish()
      // The stop event normally comes at once. Never wait for it for more than 2 s: keep what was recorded.
      await Promise.race([stopped, new Promise<void>((resolve) => window.setTimeout(resolve, STOP_WAIT_MS))])
      releaseStream(stream)
      const type = rec.mimeType || mimeType || 'audio/webm'
      return { blob: new Blob(chunks, { type }), mimeType: type, durationMs: Math.round(performance.now() - startedAt) }
    },
    cancel() {
      if (!done) finish()
      releaseStream(stream)
    },
  }
}
