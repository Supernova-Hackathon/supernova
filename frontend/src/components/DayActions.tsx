import type { DaySummary } from '../api/types'
import { speak } from '../voice/browserTts'
import { replyForm } from '../voice/language'
import { dayText } from '../voice/phrases'
import Icon from './Icon'

/**
 * Two round buttons for the page header. "Sambhlavo" reads the day summary aloud (C4.3), in the language
 * the shopkeeper last spoke; Print opens the print dialog with the print style sheet.
 */
export default function DayActions({ summary }: { summary: DaySummary | null }) {
  return (
    <>
      <button
        type="button"
        disabled={!summary}
        onClick={() => {
          if (!summary) return
          const language = replyForm()
          void speak(dayText(summary, language), language)
        }}
        aria-label="Read today's summary aloud"
        title="Read today's summary aloud"
        className="icon-btn text-brand-800"
      >
        <Icon name="speaker" />
      </button>
      <button type="button" onClick={() => window.print()} aria-label="Print" title="Print" className="icon-btn">
        <Icon name="print" />
      </button>
    </>
  )
}
