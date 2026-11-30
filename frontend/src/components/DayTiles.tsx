import type { DaySummary } from '../api/types'
import { rupees } from '../format'
import Icon, { type IconName } from './Icon'

/**
 * The day totals (C4.3): one hero card for the money received, then four tiles. Person A computes every
 * total; the tiles only show them. If the server says the totals do not match the entries, the tiles say
 * so instead of showing them.
 */
export default function DayTiles({ summary }: { summary: DaySummary }) {
  if (!summary.totals_match) {
    return (
      <p role="alert" className="flex items-start gap-2 rounded-2xl border-2 border-red-600 bg-red-50 p-4 text-lg text-red-900">
        <Icon name="alert" className="mt-0.5 size-6 shrink-0" />
        Today's totals don't match the entries. Tell the admin.
      </p>
    )
  }
  const tiles: { label: string; value: string; tone: string; icon: IconName; bg: string }[] = [
    { label: 'Cash', value: rupees(summary.cash_paise), tone: 'text-green-800', icon: 'rupee', bg: 'bg-green-50 text-green-700' },
    { label: 'UPI', value: rupees(summary.upi_paise), tone: 'text-green-800', icon: 'phone', bg: 'bg-green-50 text-green-700' },
    { label: 'Credit given', value: rupees(summary.credit_given_paise), tone: 'text-red-800', icon: 'arrow-up', bg: 'bg-red-50 text-red-700' },
    { label: 'Credit collected', value: rupees(summary.credit_collected_paise), tone: 'text-brand-800', icon: 'arrow-down', bg: 'bg-brand-50 text-brand-700' },
  ]
  return (
    <div className="flex flex-col gap-2">
      <div className="card relative overflow-hidden bg-gradient-to-br from-brand-700 to-brand-600 p-5 text-white print:border print:bg-none print:text-stone-900">
        <span aria-hidden="true" className="absolute -right-8 -top-10 size-32 rounded-full bg-white/10 print:hidden" />
        <p className="text-base text-brand-100 print:text-stone-600">Received today (Cash + UPI)</p>
        <p className="text-4xl font-extrabold tabular-nums">{rupees(summary.received_paise)}</p>
        <p className="mt-1 text-base text-brand-100 print:text-stone-600">
          {summary.txn_count} {summary.txn_count === 1 ? 'entry' : 'entries'}
        </p>
      </div>
      <dl className="grid grid-cols-2 gap-2 print:grid-cols-4 print:gap-1">
        {tiles.map((t) => (
          <div key={t.label} className="card flex items-center gap-2.5 p-3 print:p-2">
            <span aria-hidden="true" className={`flex size-9 shrink-0 items-center justify-center rounded-xl print:hidden ${t.bg}`}>
              <Icon name={t.icon} className="size-5" />
            </span>
            <div className="min-w-0">
              <dt className="text-sm leading-tight text-stone-600">{t.label}</dt>
              <dd className={`text-xl font-bold tabular-nums print:text-lg ${t.tone}`}>{t.value}</dd>
            </div>
          </div>
        ))}
      </dl>
    </div>
  )
}
