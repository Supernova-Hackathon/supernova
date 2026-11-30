import { useCallback, useEffect, useRef, useState } from 'react'
import Icon from './Icon'

/** A short "saved" message above the tab bar. `show(text)` shows it for 3.5 s. */
export function useToast() {
  const [text, setText] = useState<string | null>(null)
  const timer = useRef<number | undefined>(undefined)
  const show = useCallback((t: string) => {
    window.clearTimeout(timer.current)
    setText(t)
    timer.current = window.setTimeout(() => setText(null), 3500)
  }, [])
  useEffect(() => () => window.clearTimeout(timer.current), [])
  const toast = text ? (
    <div
      role="status"
      className="fixed inset-x-4 bottom-[calc(5rem+env(safe-area-inset-bottom))] z-30 mx-auto flex max-w-md animate-pop-in items-center gap-2 rounded-2xl bg-stone-900 px-4 py-3 text-lg text-white shadow-2xl print:hidden"
    >
      <Icon name="check" className="size-6 shrink-0 text-green-400" />
      {text}
    </div>
  ) : null
  return { show, toast }
}
