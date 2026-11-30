import Icon, { type IconName } from './Icon'

export type Tab = 'bolo' | 'aaj' | 'khata' | 'stock' | 'report'

/** Bolo sits in the middle as a raised mic button: the voice is the main way in. */
export const TABS: { id: Tab; label: string; icon: IconName }[] = [
  { id: 'aaj', label: 'Today', icon: 'today' },
  { id: 'khata', label: 'Customers', icon: 'book' },
  { id: 'bolo', label: 'Speak', icon: 'mic' },
  { id: 'stock', label: 'Stock', icon: 'box' },
  { id: 'report', label: 'Report', icon: 'chart' },
]

type Props = {
  active: Tab
  onChange: (tab: Tab) => void
}

/** The bottom tab bar. Each tab is at least 56 px high (C1.3). */
export default function TabBar({ active, onChange }: Props) {
  return (
    <nav
      aria-label="Main"
      className="fixed inset-x-0 bottom-0 z-20 border-t border-stone-200 bg-white/95 pb-[env(safe-area-inset-bottom)] backdrop-blur print:hidden"
    >
      <ul className="mx-auto flex max-w-xl items-end">
        {TABS.map((t) => {
          const isActive = t.id === active
          if (t.id === 'bolo') {
            return (
              <li key={t.id} className="flex flex-1 justify-center">
                <button
                  type="button"
                  onClick={() => onChange(t.id)}
                  aria-current={isActive ? 'page' : undefined}
                  className="-mt-6 flex min-h-14 flex-col items-center gap-0.5 pb-1.5"
                >
                  <span
                    className={`flex size-14 items-center justify-center rounded-full text-white shadow-lift ring-4 ring-white transition active:scale-95 ${
                      isActive ? 'bg-brand-700' : 'bg-brand-600'
                    }`}
                  >
                    <Icon name="mic" className="size-7" />
                  </span>
                  <span className={`text-sm font-bold ${isActive ? 'text-brand-800' : 'text-stone-500'}`}>{t.label}</span>
                </button>
              </li>
            )
          }
          return (
            <li key={t.id} className="flex-1">
              <button
                type="button"
                onClick={() => onChange(t.id)}
                aria-current={isActive ? 'page' : undefined}
                className={`flex min-h-16 w-full flex-col items-center justify-center gap-0.5 text-sm font-bold transition ${
                  isActive ? 'text-brand-800' : 'text-stone-500'
                }`}
              >
                <span
                  className={`flex h-8 w-14 items-center justify-center rounded-full transition ${
                    isActive ? 'bg-brand-100' : ''
                  }`}
                >
                  <Icon name={t.icon} className="size-6" strokeWidth={isActive ? 2.3 : 2} />
                </span>
                {t.label}
              </button>
            </li>
          )
        })}
      </ul>
    </nav>
  )
}
