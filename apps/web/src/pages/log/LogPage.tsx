import { useQuery } from '@tanstack/react-query'
import { logQuery } from '../../api/queries'
import type { LogEntry } from '../../api/types'
import { Badge } from '../../ui/badge'
import { Button } from '../../ui/button'
import { CheckField, DateField, RepositoryFilter, SearchField } from '../../ui/fields'
import { useExistingPage, useFilters, type Sorting } from '../../ui/filters'
import { formatSeconds, NONE, plural } from '../../ui/format'
import { useNow } from '../../ui/now'
import { Pager } from '../../ui/pager'
import { Card, Empty, PageHead, SectionState, TableSkeleton } from '../../ui/section'
import { Table } from '../../ui/table'
import './log.css'

const SIZE = 100 // the server decides it

export function LogPage() {
  const filters = useFilters(['search', 'repository', 'from', 'to', 'only_problems'],
    { sorts: ['time'], first: { sort: 'time', direction: 'desc' } })
  const { values, asked, page, wrongPeriod, isFiltered, set, setPage, clear, search, sorting } = filters
  // The server sorts the log by the time only and does not know `sort`, so it is left out.
  const query = useQuery(logQuery({
    search: asked.search, repository: asked.repository, from: asked.from, to: asked.to,
    only_problems: asked.only_problems === 'true', direction: asked.direction, page: asked.page,
  }))
  useExistingPage(filters, query, SIZE)
  return (
    <>
      <PageHead title="Log" text="What the bot and the team leads did, the newest first." />
      <div className="filters">
        <SearchField {...search} placeholder="Text of an entry" />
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
            <LogTable entries={entries} sorting={sorting} />
            <Pager page={page} size={SIZE} total={total} onPage={setPage} />
          </Card>
        )}
      </SectionState>
    </>
  )
}

function LogTable({ entries, sorting }: { entries: LogEntry[]; sorting: Sorting }) {
  const now = useNow()
  return (
    <Table label="Log" rows={entries} rowKey={({ id }) => id} sorting={sorting} columns={[
      { title: 'Time', sort: 'time', first: 'desc', cell: ({ at }) => (
        <span className="mono log-time">{formatSeconds(at, now)}</span>
      ) },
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
