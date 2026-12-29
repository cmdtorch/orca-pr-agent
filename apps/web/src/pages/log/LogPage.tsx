import { useQuery } from '@tanstack/react-query'
import { logQuery } from '../../api/queries'
import type { LogEntry } from '../../api/types'
import { Badge } from '../../ui/badge'
import { Button } from '../../ui/button'
import { CheckField, DateField, RepositoryFilter } from '../../ui/fields'
import { useFilters } from '../../ui/filters'
import { formatSeconds, NONE, plural } from '../../ui/format'
import { useNow } from '../../ui/now'
import { Pager } from '../../ui/pager'
import { Card, Empty, PageHead, SectionState, TableSkeleton } from '../../ui/section'
import { Table } from '../../ui/table'
import './log.css'

const SIZE = 100 // the server decides it

export function LogPage() {
  const { values, asked, page, wrongPeriod, isFiltered, set, setPage, clear } =
    useFilters(['repository', 'from', 'to', 'only_problems'])
  const query = useQuery(logQuery({ ...asked, only_problems: asked.only_problems === 'true' }))
  return (
    <>
      <PageHead title="Log" text="What the bot and the team leads did, the newest first." />
      <div className="filters">
        <RepositoryFilter value={values.repository} onChange={(repository) => set({ repository })} />
        <DateField label="From" value={values.from} onChange={(from) => set({ from })} error={wrongPeriod} />
        <DateField label="To" value={values.to} onChange={(to) => set({ to })} />
        <CheckField label="Only problems" value={values.only_problems === 'true'}
          onChange={(isOn) => set({ only_problems: isOn ? 'true' : '' })} />
      </div>
      <SectionState query={query} skeleton={<TableSkeleton />} isEmpty={({ total }) => total === 0}
        empty={isFiltered
          ? (
            <Empty icon="log" title="No entries found" text="No entry matches these filters.">
              <Button onClick={clear}>Clear filters</Button>
            </Empty>
          )
          : <Empty icon="log" title="No entries found" text="What the bot and the team leads do shows up here." />}>
        {({ total, entries }) => (
          <Card flush title={plural(total, 'entry', 'entries')}>
            <LogTable entries={entries} />
            <Pager page={page} size={SIZE} total={total} onPage={setPage} />
          </Card>
        )}
      </SectionState>
    </>
  )
}

function LogTable({ entries }: { entries: LogEntry[] }) {
  const now = useNow()
  return (
    <Table label="Log" rows={entries} rowKey={({ id }) => id} columns={[
      { title: 'Time', cell: ({ at }) => <span className="mono log-time">{formatSeconds(at, now)}</span> },
      { title: 'Repository', cell: ({ repository, number }) => (
        repository ? <div className="mono log-repository">{repository}{number !== null && ` #${number}`}</div> : NONE
      ) },
      { title: 'Entry', cell: ({ text, problem }) => (
        <div className="log-text">
          {problem ? <><Badge tone="bad">Problem</Badge> <span className="problem">{text}</span></> : text}
        </div>
      ) },
      { title: 'Team lead', cell: ({ login }) => <div className="log-login">{login ?? NONE}</div> },
    ]} />
  )
}
