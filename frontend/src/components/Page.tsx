import type { ReactNode } from 'react'
import Icon from './Icon'

type Props = {
  title: string
  /** A small line under the title, for example the date. */
  subtitle?: ReactNode
  /** Buttons on the right of the title. */
  actions?: ReactNode
  /** Shows a back arrow before the title. */
  onBack?: () => void
  backLabel?: string
  children?: ReactNode
}

/** The common page frame: a heading row and the page content. */
export default function Page({ title, subtitle, actions, onBack, backLabel = 'Pachha', children }: Props) {
  return (
    <section className="mx-auto flex w-full max-w-xl flex-col gap-4 px-4 pb-6 pt-5">
      <header className="flex items-center gap-3">
        {onBack && (
          <button type="button" onClick={onBack} aria-label={backLabel} className="icon-btn -ml-1 print:hidden">
            <Icon name="back" />
          </button>
        )}
        <div className="min-w-0 flex-1">
          <h1 className="truncate text-[1.65rem] font-extrabold leading-tight tracking-tight">{title}</h1>
          {subtitle && <p className="text-base text-stone-500">{subtitle}</p>}
        </div>
        {actions && <div className="flex shrink-0 items-center gap-2 print:hidden">{actions}</div>}
      </header>
      {children}
    </section>
  )
}
