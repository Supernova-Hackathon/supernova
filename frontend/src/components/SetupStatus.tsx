import { useEffect, useState } from 'react'
import { getStatus } from '../api/client'
import type { StatusResponse } from '../api/types'

// Friendly names for each provider (C1.5).
const NAMES: Record<string, string> = {
  openai: 'OpenAI',
  rules: 'Demo parser (no AI key)',
}
const BROWSER: Record<'stt' | 'tts', string> = { stt: 'Browser speech', tts: 'Browser voice' }

function providerName(cap: 'stt' | 'llm' | 'tts', id: string): string {
  if (id === 'browser' && cap !== 'llm') return BROWSER[cap]
  return NAMES[id] ?? id
}

type Row = { label: string; source: string; note?: string }

function rows(s: StatusResponse): Row[] {
  const note = (active: string) => (active !== 'openai' ? `OpenAI: ${s.openai_key}` : undefined)
  return [
    { label: 'Speech in', source: providerName('stt', s.stt.active), note: note(s.stt.active) },
    { label: 'Understanding', source: providerName('llm', s.llm.active), note: note(s.llm.active) },
    { label: 'Speech out', source: providerName('tts', s.tts.active) },
    // /api/status has no share field. Sharing is always a signed link.
    { label: 'Share', source: 'Link' },
  ]
}

/** Shows which provider serves each capability. Never shows a key value; the API never sends one. */
export default function SetupStatus() {
  const [status, setStatus] = useState<StatusResponse | null>(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    const ctrl = new AbortController()
    getStatus(ctrl.signal)
      .then(setStatus)
      .catch((e: unknown) => {
        if (!(e instanceof DOMException && e.name === 'AbortError')) setFailed(true)
      })
    return () => ctrl.abort()
  }, [])

  return (
    <section aria-labelledby="setup-status" className="rounded-xl border border-stone-200 bg-white p-4">
      <h2 id="setup-status" className="text-lg font-bold">
        Setup status
      </h2>

      {failed && <p className="mt-2 text-red-700">Server not reachable.</p>}
      {!failed && !status && <p className="mt-2 text-stone-500">Loading…</p>}

      {status && (
        <dl className="mt-3 divide-y divide-stone-100">
          {rows(status).map((r) => (
            <div key={r.label} className="flex items-start justify-between gap-3 py-2">
              <dt className="text-stone-600">{r.label}</dt>
              <dd className="text-right">
                <span className="inline-flex items-center gap-2 font-semibold">
                  <span aria-hidden="true" className="size-2.5 shrink-0 rounded-full bg-green-600" />
                  {r.source}
                </span>
                {/* With no key, the fallback rows say why: "OpenAI: key not set". */}
                {r.note && <span className="block text-sm text-stone-500">{r.note}</span>}
              </dd>
            </div>
          ))}
        </dl>
      )}
    </section>
  )
}
