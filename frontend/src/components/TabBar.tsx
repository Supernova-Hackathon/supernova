export type Tab = 'bolo' | 'aaj' | 'khata' | 'stock' | 'report'

export const TABS: { id: Tab; label: string }[] = [
  { id: 'bolo', label: 'Bolo' },
  { id: 'aaj', label: 'Aaj' },
  { id: 'khata', label: 'Khata' },
  { id: 'stock', label: 'Stock' },
  { id: 'report', label: 'Report' },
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
      className="fixed inset-x-0 bottom-0 z-10 border-t border-stone-200 bg-white pb-[env(safe-area-inset-bottom)] print:hidden"
    >
      <ul className="mx-auto flex max-w-xl">
        {TABS.map((t) => {
          const isActive = t.id === active
          return (
            <li key={t.id} className="flex-1">
              <button
                type="button"
                onClick={() => onChange(t.id)}
                aria-current={isActive ? 'page' : undefined}
                className={`flex min-h-14 w-full items-center justify-center border-t-4 text-base font-semibold ${
                  isActive ? 'border-teal-700 text-teal-800' : 'border-transparent text-stone-500'
                }`}
              >
                {t.label}
              </button>
            </li>
          )
        })}
      </ul>
    </nav>
  )
}
