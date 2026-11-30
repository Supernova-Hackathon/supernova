import { useRef, useState } from 'react'
import { share } from '../api/client'
import { messageFor } from '../api/messages'
import type { ShareResponse } from '../api/types'
import Icon from './Icon'

/**
 * Share a customer statement (C4.4): POST /api/share/{customer_id} makes a signed link. Then
 * Copy link, Print (opens the statement and its print dialog) and WhatsApp (opens the wa.me link: the
 * shopkeeper sends the message in WhatsApp; there is no WhatsApp API).
 */
export default function SharePanel({ customerId }: { customerId: string }) {
  const [link, setLink] = useState<ShareResponse | null>(null)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState<string | null>(null)
  const urlRef = useRef<HTMLInputElement>(null)

  const makeLink = async () => {
    setBusy(true)
    setMessage(null)
    try {
      setLink(await share(customerId))
    } catch (err) {
      setMessage(messageFor(err))
    } finally {
      setBusy(false)
    }
  }

  /** The clipboard API needs a secure page (https or localhost). On plain http, select the link instead. */
  const copy = async () => {
    if (!link) return
    try {
      await navigator.clipboard.writeText(link.url)
      setMessage('Link copy thai gai.')
    } catch {
      urlRef.current?.select()
      setMessage('Link select kari chhe. Copy karo.')
    }
  }

  if (!link) {
    return (
      <div className="flex flex-col gap-2 print:hidden">
        <button
          type="button"
          onClick={makeLink}
          disabled={busy}
          aria-busy={busy}
          className="btn-secondary min-h-12 w-full"
        >
          <Icon name="share" className="size-5" />
          {busy ? 'Link bane chhe…' : 'Hisaab share karo'}
        </button>
        {message && <p role="alert" className="text-red-700">{message}</p>}
      </div>
    )
  }

  return (
    <section aria-label="Share the statement" className="card flex flex-col gap-2 p-4 print:hidden">
      <label htmlFor="share-url" className="text-sm text-stone-600">
        Statement link
      </label>
      <input
        id="share-url"
        ref={urlRef}
        readOnly
        value={link.url}
        onFocus={(e) => e.currentTarget.select()}
        className="min-h-11 w-full rounded-lg border border-stone-300 bg-stone-50 px-2 text-sm"
      />
      <div className="grid grid-cols-3 gap-2">
        <button type="button" onClick={copy} className="btn min-h-12 border-2 border-brand-700 bg-white px-2 text-base text-brand-800">
          Copy link
        </button>
        <button
          type="button"
          onClick={() => window.open(`${link.link}?print=1`, '_blank', 'noopener')}
          className="btn min-h-12 border-2 border-brand-700 bg-white px-2 text-base text-brand-800"
        >
          Print
        </button>
        <button
          type="button"
          onClick={() => window.open(link.whatsapp_url, '_blank', 'noopener')}
          className="btn min-h-12 bg-green-600 px-2 text-base text-white"
        >
          WhatsApp
        </button>
      </div>
      {message && (
        <p role="status" className="text-green-800">
          {message}
        </p>
      )}
    </section>
  )
}
