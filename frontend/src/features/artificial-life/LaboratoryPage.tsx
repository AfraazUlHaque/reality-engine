/** Where the rules are changed: a dish for one body, and the settings of whole worlds. */
import { useState } from 'react'
import { ErrorNote, PageHeader, Spinner, Tabs } from '../../components/ui'
import { useCellRule } from '../../hooks/useCellRule'
import { useMeta } from '../../hooks/useMeta'
import { SpecimenDish } from './SpecimenDish'
import { WorldRules } from './WorldRules'

type Tab = 'dish' | 'world'

const TABS: ReadonlyArray<{ id: Tab; label: string }> = [
  { id: 'dish', label: 'Specimen dish' },
  { id: 'world', label: 'World rules' },
]

export default function LaboratoryPage() {
  const [tab, setTab] = useState<Tab>('dish')
  const { meta, error: metaError } = useMeta()
  const { cells, error, retry } = useCellRule()

  return (
    <div className="flex h-full min-h-0 flex-col">
      <PageHeader title="Laboratory" subtitle="Grow one body and take it apart, or rewrite the rules of a world." />
      <Tabs label="Laboratory views" tabs={TABS} value={tab} onChange={setTab} />
      <div key={tab} className="min-h-0 flex-1 overflow-y-auto p-3">
        {error || metaError ? (
          <ErrorNote message={error ?? metaError!} onRetry={retry} />
        ) : !meta || !cells ? (
          <Spinner label="Preparing the laboratory" />
        ) : tab === 'dish' ? (
          <SpecimenDish cells={cells} archetypes={meta.archetypes} />
        ) : (
          <WorldRules meta={meta} />
        )}
      </div>
    </div>
  )
}
