export type MicState = 'idle' | 'listening' | 'thinking'

type Props = {
  state: MicState
  onPress: () => void
}

const LABEL: Record<MicState, string> = {
  idle: 'Start speaking',
  listening: 'Stop listening',
  thinking: 'Understanding',
}

/** The large mic button, 128 px or more (C1.4). Tap to start, tap again to stop (C3.1). */
export default function MicButton({ state, onPress }: Props) {
  const color =
    state === 'listening' ? 'animate-pulse bg-red-600' : state === 'thinking' ? 'bg-stone-400' : 'bg-teal-700'
  return (
    <button
      type="button"
      onClick={onPress}
      disabled={state === 'thinking'}
      aria-label={LABEL[state]}
      aria-pressed={state === 'listening'}
      aria-busy={state === 'thinking'}
      className={`flex size-32 items-center justify-center rounded-full text-white shadow-lg transition active:scale-95 ${color}`}
    >
      {state === 'thinking' ? (
        <svg viewBox="0 0 24 24" className="size-14 animate-spin" aria-hidden="true">
          <circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" strokeWidth={2.5} strokeDasharray="42 16" />
        </svg>
      ) : (
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} className="size-14" aria-hidden="true">
          {state === 'listening' ? (
            <rect x="7" y="7" width="10" height="10" rx="1.5" fill="currentColor" />
          ) : (
            <>
              <rect x="9" y="2" width="6" height="12" rx="3" />
              <path d="M5 11a7 7 0 0 0 14 0M12 18v4M8 22h8" strokeLinecap="round" />
            </>
          )}
        </svg>
      )}
    </button>
  )
}
