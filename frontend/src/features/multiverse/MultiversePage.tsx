/** Alternative universes: watch them side by side, or repeat them over seeds. */
import { useState } from 'react'
import { PageHeader, Tabs } from '../../components/ui'
import { LiveView } from './LiveView'
import { TrialsView } from './TrialsView'

type Tab = 'live' | 'trials'

const TABS: ReadonlyArray<{ id: Tab; label: string }> = [
  { id: 'live', label: 'Watch side by side' },
  { id: 'trials', label: 'Repeated trials' },
]

export default function MultiversePage() {
  const [tab, setTab] = useState<Tab>('live')
  return (
    <div className="flex h-full min-h-0 flex-col">
      <PageHeader title="Multiverse" subtitle="The same beginning under different rules." />
      <Tabs label="Multiverse views" tabs={TABS} value={tab} onChange={setTab} />
      <div key={tab} className="min-h-0 flex-1 overflow-y-auto p-3">
        {tab === 'live' ? <LiveView /> : <TrialsView />}
      </div>
    </div>
  )
}
