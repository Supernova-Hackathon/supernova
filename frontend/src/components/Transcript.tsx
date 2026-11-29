type Props = {
  text: string
  /** Where the text came from, for example "OpenAI", "Browser speech" or "Typed" (C3.4). */
  source?: string
}

/** The last thing the shopkeeper said or typed. */
export default function Transcript({ text, source }: Props) {
  return (
    <div aria-live="polite" className="min-h-16 rounded-xl border border-stone-200 bg-white p-3">
      {text ? (
        <>
          <p className="text-lg">{text}</p>
          {source && <p className="mt-1 text-sm text-stone-500">{source}</p>}
        </>
      ) : (
        <p className="text-stone-400">Mic dabavo ane bolo, athva niche lakho.</p>
      )}
    </div>
  )
}
