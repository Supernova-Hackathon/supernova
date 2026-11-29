import type { DaySummary } from '../api/types'
import { rupees } from '../format'

/**
 * The five day totals as large tiles (C4.3). Person A computes every total; the tiles only show them.
 * If the server says the totals do not match the entries, the tiles say so instead of showing them.
 */
export default function DayTiles({ summary }: { summary: DaySummary }) {
  if (!summary.totals_match) {
    return (
      <p role="alert" className="rounded-xl border-2 border-red-600 bg-red-50 p-3 text-lg text-red-900">
        Aaj na total entries sathe malta nathi. Admin ne kaho.
      </p>
    )
  }
  const tiles: { label: string; value: string; tone: string }[] = [
    { label: 'Cash', value: rupees(summary.cash_paise), tone: 'text-green-800' },
    { label: 'UPI', value: rupees(summary.upi_paise), tone: 'text-green-800' },
    { label: 'Udhaar aapyu', value: rupees(summary.credit_given_paise), tone: 'text-red-800' },
    { label: 'Udhaar aavyu', value: rupees(summary.credit_collected_paise), tone: 'text-teal-800' },
    { label: 'Entries', value: String(summary.txn_count), tone: 'text-stone-900' },
  ]
  return (
    <dl className="grid grid-cols-2 gap-2 print:grid-cols-5 print:gap-1">
      {tiles.map((t, i) => (
        <div
          key={t.label}
          className={`rounded-xl border border-stone-200 bg-white p-3 print:p-2 ${i === tiles.length - 1 ? 'col-span-2 print:col-span-1' : ''}`}
        >
          <dt className="text-sm text-stone-600">{t.label}</dt>
          <dd className={`text-2xl font-bold tabular-nums print:text-lg ${t.tone}`}>{t.value}</dd>
        </div>
      ))}
    </dl>
  )
}
