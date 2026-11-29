import { useState } from 'react'
import TabBar, { type Tab } from './components/TabBar'
import Aaj from './pages/Aaj'
import Bolo from './pages/Bolo'
import Khata from './pages/Khata'
import Report from './pages/Report'
import Statement from './pages/Statement'
import Stock from './pages/Stock'

const PAGES: Record<Tab, () => JSX.Element> = {
  bolo: Bolo,
  aaj: Aaj,
  khata: Khata,
  stock: Stock,
  report: Report,
}

/** /s/<token> is the read-only customer statement (C4.4): no tabs, no login. nginx serves index.html. */
const STATEMENT = /^\/s\/([^/]+)\/?$/.exec(location.pathname)

export default function App() {
  if (STATEMENT) return <Statement token={decodeURIComponent(STATEMENT[1])} />
  return <Shop />
}

function Shop() {
  // The Bolo tab opens first (C1.3).
  const [tab, setTab] = useState<Tab>('bolo')
  const Current = PAGES[tab]
  return (
    <div className="flex min-h-dvh flex-col">
      {/* Bottom padding keeps the content clear of the fixed tab bar. */}
      <main className="flex-1 pb-[calc(3.5rem+env(safe-area-inset-bottom)+1rem)]">
        <Current />
      </main>
      <TabBar active={tab} onChange={setTab} />
    </div>
  )
}
