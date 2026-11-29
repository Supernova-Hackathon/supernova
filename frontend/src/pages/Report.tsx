import Page from '../components/Page'
import SetupStatus from '../components/SetupStatus'

export default function Report() {
  return (
    <Page title="Report">
      <p className="text-stone-500">The day summary, customer statements and printable reports show here.</p>
      {/* The Setup status panel stays at the bottom of the Report tab (C1.5). */}
      <SetupStatus />
    </Page>
  )
}
