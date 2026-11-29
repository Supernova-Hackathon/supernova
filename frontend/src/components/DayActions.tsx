import type { DaySummary } from '../api/types'
import { speak } from '../voice/browserTts'
import { dayText } from '../voice/phrases'

/** "Bolo" speaks the day summary (C4.3); Print opens the print dialog with the print style sheet. */
export default function DayActions({ summary }: { summary: DaySummary | null }) {
  return (
    <div className="flex gap-2 print:hidden">
      <button
        type="button"
        disabled={!summary}
        onClick={() => summary && void speak(dayText(summary, 'gu-Latn'), 'gu-Latn')}
        className="btn min-h-12 flex-1 bg-teal-700 text-white disabled:bg-stone-300"
      >
        Bolo
      </button>
      <button
        type="button"
        onClick={() => window.print()}
        className="btn min-h-12 flex-1 border-2 border-teal-700 bg-white text-teal-800"
      >
        Print
      </button>
    </div>
  )
}
