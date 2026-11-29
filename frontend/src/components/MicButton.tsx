export type MicState = 'idle' | 'listening'

type Props = {
  state: MicState
  onPress: () => void
}

/** The large mic button, 128 px (C1.4). C3.1 adds the recording. */
export default function MicButton({ state, onPress }: Props) {
  const listening = state === 'listening'
  return (
    <button
      type="button"
      onClick={onPress}
      aria-label={listening ? 'Stop listening' : 'Start speaking'}
      aria-pressed={listening}
      className={`flex size-32 items-center justify-center rounded-full text-white shadow-lg transition active:scale-95 ${
        listening ? 'animate-pulse bg-red-600' : 'bg-teal-700'
      }`}
    >
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} className="size-14" aria-hidden="true">
        <rect x="9" y="2" width="6" height="12" rx="3" />
        <path d="M5 11a7 7 0 0 0 14 0M12 18v4M8 22h8" strokeLinecap="round" />
      </svg>
    </button>
  )
}
