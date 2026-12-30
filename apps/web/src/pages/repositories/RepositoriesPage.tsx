import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { turnOff, turnOn } from '../../api/actions'
import { keys, queueQuery, repositoriesQuery } from '../../api/queries'
import type { Repository } from '../../api/types'
import { useAction } from '../../ui/action'
import { Badge } from '../../ui/badge'
import { Button, LinkButton } from '../../ui/button'
import { ConfirmDialog } from '../../ui/dialog'
import { SearchField, SelectField, Switch } from '../../ui/fields'
import { useFilters } from '../../ui/filters'
import { NONE, plural } from '../../ui/format'
import { useLocalList } from '../../ui/local-list'
import { Pager } from '../../ui/pager'
import { Card, Empty, PageHead, SectionState, TableSkeleton } from '../../ui/section'
import { Table, type Column } from '../../ui/table'

const STATE_CHOICES = [{ value: 'on', text: 'On' }, { value: 'off', text: 'Off' }]

const SORTS = {
  name: ({ name }: Repository) => name,
  state: (repository: Repository) => stateText(repository),
  own_rules: ({ own_rules }: Repository) => own_rules,
}
const SORT_KEYS = Object.keys(SORTS) as (keyof typeof SORTS)[]

const COLUMNS: Column<Repository>[] = [
  { title: 'Repository', sort: 'name', cell: ({ name }) => <span className="mono">{name}</span> },
  { title: 'State', sort: 'state', cell: (repository) => <RepositoryState repository={repository} /> },
  { title: 'Own rules', sort: 'own_rules', first: 'desc', cell: ({ own_rules }) => (
    own_rules ? plural(own_rules, 'rule') : NONE
  ) },
  { title: 'Review', cell: (repository) => <ReviewSwitch repository={repository} /> },
  { title: '', cell: ({ name }) => <LinkButton to={`/repositories/${name}`}>Rules</LinkButton> },
]

export function RepositoriesPage() {
  const query = useQuery(repositoriesQuery())
  const filters = useFilters(['search', 'state'], { sorts: SORT_KEYS, first: { sort: 'name', direction: 'asc' } })
  const { values, set } = filters
  const list = useLocalList({
    rows: query.data, filters, sorts: SORTS,
    searched: ({ name }) => name,
    matches: ({ is_on }) => !values.state || values.state === (is_on ? 'on' : 'off'),
  })
  return (
    <>
      <PageHead title="Repositories" text="The bot reviews new pull requests in every repository that is on." />
      <div className="filters">
        <SearchField {...filters.search} placeholder="Name of a repository" />
        <SelectField label="State" all="All states" value={values.state} options={STATE_CHOICES}
          onChange={(state) => set({ state })} />
      </div>
      <SectionState query={query} skeleton={<TableSkeleton />} isEmpty={(all) => all.length === 0}
        empty={(
          <Empty icon="repositories" title="No repositories yet"
            text="Install the GitHub App on a repository. It shows up here after that." />
        )}>
        {() => (list.total === 0 ? (
          <Empty icon="repositories" title="No repositories found" text="Nothing matches the search and the filters.">
            <Button onClick={filters.clear}>Clear filters</Button>
          </Empty>
        ) : (
          <Card flush title={plural(list.total, 'repository', 'repositories')}>
            <Table label="Repositories" columns={COLUMNS} rows={list.rows} rowKey={({ name }) => name}
              sorting={list.sorting} />
            <Pager {...list.pager} />
          </Card>
        ))}
      </SectionState>
    </>
  )
}

function stateText({ is_on, turned_off_by }: Repository): string {
  if (is_on) return 'On'
  return turned_off_by === 'server_file' ? 'Off by the server file' : 'Off'
}

function RepositoryState({ repository }: { repository: Repository }) {
  return <Badge tone={repository.is_on ? 'ok' : undefined}>{stateText(repository)}</Badge>
}

/** It turns a repository on at once, and asks before it turns one off. */
function ReviewSwitch({ repository: { name, is_on, turned_off_by } }: { repository: Repository }) {
  const [asks, setAsks] = useState(false)
  const { run, isRunning } = useAction(() => turnOn(name), { refresh: [keys.repositories] })
  return (
    <>
      <Switch label={`Reviews of ${name}`} value={is_on} disabled={turned_off_by === 'server_file' || isRunning}
        onChange={(on) => (on ? run() : setAsks(true))} />
      {asks && <TurnOffDialog repository={name} onClose={() => setAsks(false)} />}
    </>
  )
}

function TurnOffDialog({ repository, onClose }: { repository: string; onClose: () => void }) {
  const { data: queue } = useQuery(queueQuery())
  const waiting = queue?.filter((entry) => entry.repository === repository && entry.state === 'waiting').length
  return (
    <ConfirmDialog title={`Turn off ${repository}?`} confirm="Turn off" keep="Keep it on"
      action={() => turnOff(repository)} refresh={[keys.repositories, keys.queue, keys.status]} onClose={onClose}>
      <p>{cancelled(waiting)} A running review finishes.</p>
      <p className="muted">The bot starts no new reviews here until you turn it on again.</p>
    </ConfirmDialog>
  )
}

/** undefined: the queue is not here yet, or did not load. */
function cancelled(waiting: number | undefined): string {
  if (waiting === undefined) return 'The waiting reviews of this repository will be cancelled.'
  if (waiting === 0) return 'No review of this repository waits.'
  return `${plural(waiting, 'waiting review')} of this repository will be cancelled.`
}
