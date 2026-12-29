import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { turnOff, turnOn } from '../../api/actions'
import { keys, queueQuery, repositoriesQuery } from '../../api/queries'
import type { Repository } from '../../api/types'
import { useAction } from '../../ui/action'
import { Badge } from '../../ui/badge'
import { LinkButton } from '../../ui/button'
import { ConfirmDialog } from '../../ui/dialog'
import { Switch } from '../../ui/fields'
import { NONE, plural } from '../../ui/format'
import { Card, Empty, PageHead, SectionState, TableSkeleton } from '../../ui/section'
import { Table, type Column } from '../../ui/table'

const COLUMNS: Column<Repository>[] = [
  { title: 'Repository', cell: ({ name }) => <span className="mono">{name}</span> },
  { title: 'State', cell: (repository) => <RepositoryState repository={repository} /> },
  { title: 'Own rules', cell: ({ own_rules }) => (own_rules ? plural(own_rules, 'rule') : NONE) },
  { title: 'Review', cell: (repository) => <ReviewSwitch repository={repository} /> },
  { title: '', cell: ({ name }) => <LinkButton to={`/repositories/${name}`}>Rules</LinkButton> },
]

export function RepositoriesPage() {
  const query = useQuery(repositoriesQuery())
  return (
    <>
      <PageHead title="Repositories" text="The bot reviews new pull requests in every repository that is on." />
      <SectionState query={query} skeleton={<TableSkeleton />} isEmpty={(list) => list.length === 0}
        empty={(
          <Empty icon="repositories" title="No repositories yet"
            text="Install the GitHub App on a repository. It shows up here after that." />
        )}>
        {(list) => (
          <Card flush title={plural(list.length, 'repository', 'repositories')}>
            <Table label="Repositories" columns={COLUMNS} rows={list} rowKey={({ name }) => name} />
          </Card>
        )}
      </SectionState>
    </>
  )
}

function RepositoryState({ repository: { is_on, turned_off_by } }: { repository: Repository }) {
  if (is_on) return <Badge tone="ok">On</Badge>
  return <Badge>{turned_off_by === 'server_file' ? 'Off by the server file' : 'Off'}</Badge>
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
