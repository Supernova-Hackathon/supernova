import type { ReactNode } from 'react'

/** The common page frame: a heading and the page content. */
export default function Page({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <section className="mx-auto flex w-full max-w-xl flex-col gap-4 px-4 py-5">
      <h1 className="text-2xl font-bold">{title}</h1>
      {children}
    </section>
  )
}
