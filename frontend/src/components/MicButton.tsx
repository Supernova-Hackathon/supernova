import Icon from './Icon'

export type MicState = 'idle' | 'listening' | 'thinking'

type Props = {
  state: MicState
  onPress: () => void
  /** A smaller mic while a card is open, so the card has room. */
  compact?: boolean
}

const LABEL: Record<MicState, string> = {
  idle: 'Start speaking',
  listening: 'Stop listening',
  thinking: 'Understanding',
}

/** The large mic button, 128 px or more (C1.4). Tap to start, tap again to stop (C3.1). */
export default function MicButton({ state, onPress, compact = false }: Props) {
  const size = compact ? 'size-32' : 'size-44'
  const color =
    state === 'listening'
      ? 'bg-gradient-to-br from-rose-500 to-red-600 shadow-[0_12px_40px_-8px_rgb(220_38_38/0.6)]'
      : state === 'thinking'
        ? 'bg-gradient-to-br from-stone-400 to-stone-500'
        : 'bg-gradient-to-br from-brand-500 to-brand-700 shadow-lift'
  return (
    <div className={`relative flex items-center justify-center ${size}`}>
      {/* Rings that ripple out while listening; a soft halo while idle. */}
      {state === 'listening' && (
        <>
          <span aria-hidden="true" className="absolute inset-0 animate-ripple rounded-full bg-red-500" />
          <span aria-hidden="true" className="absolute inset-0 animate-ripple rounded-full bg-red-500 [animation-delay:0.6s]" />
          <span aria-hidden="true" className="absolute inset-0 animate-ripple rounded-full bg-red-500 [animation-delay:1.2s]" />
        </>
      )}
      {state === 'idle' && (
        <span aria-hidden="true" className="absolute -inset-4 rounded-full bg-brand-200/50 animate-breathe" />
      )}
      <button
        type="button"
        onClick={onPress}
        disabled={state === 'thinking'}
        aria-label={LABEL[state]}
        aria-pressed={state === 'listening'}
        aria-busy={state === 'thinking'}
        className={`relative flex ${size} items-center justify-center rounded-full text-white ring-8 ring-white transition active:scale-95 ${color}`}
      >
        {state === 'thinking' ? (
          <svg viewBox="0 0 24 24" className={compact ? 'size-14 animate-spin' : 'size-20 animate-spin'} aria-hidden="true">
            <circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" strokeWidth={2.5} strokeDasharray="42 16" strokeLinecap="round" />
          </svg>
        ) : (
          <Icon name={state === 'listening' ? 'stop' : 'mic'} className={compact ? 'size-14' : 'size-20'} strokeWidth={1.8} />
        )}
      </button>
    </div>
  )
}
