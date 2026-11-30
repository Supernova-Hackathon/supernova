import { useEffect, useId, useRef, type ReactNode } from 'react'
import Icon from './Icon'

type Props = {
  title: string
  onClose: () => void
  children: ReactNode
}

/**
 * A bottom sheet for the edit flows: it slides up over the page, keeps focus inside, and closes on Esc,
 * on the ✕ button or on a tap outside. On a wide screen it sits in the middle.
 */
export default function Sheet({ title, onClose, children }: Props) {
  const panel = useRef<HTMLDivElement>(null)
  const titleId = useId()

  useEffect(() => {
    const before = document.activeElement as HTMLElement | null
    panel.current?.focus()
    const prevOverflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'

    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault()
        onClose()
        return
      }
      if (e.key !== 'Tab' || !panel.current) return
      // Keep Tab inside the sheet.
      const focusable = panel.current.querySelectorAll<HTMLElement>(
        'button:not([disabled]), input:not([disabled]), textarea:not([disabled]), select:not([disabled]), a[href], [tabindex]:not([tabindex="-1"])',
      )
      if (!focusable.length) return
      const first = focusable[0]
      const last = focusable[focusable.length - 1]
      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault()
        last.focus()
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault()
        first.focus()
      }
    }
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('keydown', onKey)
      document.body.style.overflow = prevOverflow
      before?.focus?.()
    }
  }, [onClose])

  return (
    <div className="fixed inset-0 z-40 flex items-end justify-center sm:items-center print:hidden">
      <div aria-hidden="true" onClick={onClose} className="absolute inset-0 animate-fade-in bg-stone-900/50" />
      <div
        ref={panel}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        tabIndex={-1}
        className="relative flex max-h-[92dvh] w-full max-w-xl animate-slide-up flex-col rounded-t-3xl bg-stone-50 shadow-2xl outline-none sm:m-4 sm:rounded-3xl"
      >
        <div className="flex justify-center pt-2 sm:hidden" aria-hidden="true">
          <span className="h-1.5 w-12 rounded-full bg-stone-300" />
        </div>
        <div className="flex items-center gap-3 px-5 pb-2 pt-3">
          <h2 id={titleId} className="flex-1 text-xl font-extrabold">
            {title}
          </h2>
          <button type="button" onClick={onClose} aria-label="Bandh karo" className="icon-btn size-11">
            <Icon name="close" />
          </button>
        </div>
        <div className="flex flex-col gap-4 overflow-y-auto px-5 pb-[calc(1.25rem+env(safe-area-inset-bottom))] pt-1">{children}</div>
      </div>
    </div>
  )
}
