import { useQuery } from '@tanstack/react-query'
import { useId, type ReactNode } from 'react'
import { Link } from 'react-router'
import { limitsQuery, statisticsQuery } from '../../api/queries'
import type { ReviewGroup, Statistics } from '../../api/types'
import { Bar, ColumnChart } from '../../ui/chart'
import { ChoiceBar, RepositoryFilter } from '../../ui/fields'
import { useFilters } from '../../ui/filters'
import {
  capitalize, formatDay, formatDuration, formatPercent, formatReset, formatTokens, formatWeekday, NONE, plural,
} from '../../ui/format'
import { usedNow } from '../../ui/limit'
import { useLocalList } from '../../ui/local-list'
import { useNow } from '../../ui/now'
import { Pager } from '../../ui/pager'
import { Card, CardSkeletons, Empty, PageHead, SectionState, Skeleton } from '../../ui/section'
import { Table } from '../../ui/table'
import './overview.css'

const PERIODS = [
  { value: '7', text: '7 days' },
  { value: '30', text: '30 days' },
  { value: '90', text: '90 days' },
  { value: '365', text: '1 year' },
]
const FIRST_PERIOD = '7'

const SEVERITY_COLORS: Record<string, string> = {
  critical: 'var(--critical)', major: 'var(--major)', minor: 'var(--minor)',
}
const CATEGORIES: Record<string, string> = { api: 'API contract', spec: 'Specification', rules: 'Team rule' }

export function OverviewPage() {
  const { values, set } = useFilters(['repository', 'days'])
  const days = PERIODS.some(({ value }) => value === values.days) ? values.days : FIRST_PERIOD
  const filters = `${days} ${values.repository}`
  const query = useQuery(statisticsQuery({ days: Number(days), repository: values.repository || undefined }))
  return (
    <>
      <PageHead title="Overview" text="Published reviews and their findings. Days are in UTC.">
        <RepositoryFilter value={values.repository} onChange={(repository) => set({ repository })} />
        <ChoiceBar label="Period" options={PERIODS} value={days}
          onChange={(days) => set({ days: days === FIRST_PERIOD ? '' : days })} />
      </PageHead>
      <SectionState query={query} skeleton={<OverviewSkeleton />} isEmpty={({ totals }) => totals.reviews === 0}
        empty={<Empty icon="overview" title="No reviews in this period"
          text="Published reviews show up here. Choose a longer period or another repository." />}>
        {(statistics) => (
          <>
            <Numbers statistics={statistics} />
            <div className="grid-wide">
              <ReviewsPerDay statistics={statistics} />
              <Severities statistics={statistics} />
            </div>
            <Categories categories={statistics.categories} />
            <Groups title="Repositories" name="Repository" groups={statistics.repositories} filters={filters} />
            <Groups title="Authors" name="Author" groups={statistics.authors} filters={filters} />
          </>
        )}
      </SectionState>
    </>
  )
}

function Numbers({ statistics: { totals, medians, severities, repositories } }: { statistics: Statistics }) {
  const critical = severities.find(({ name }) => name === 'critical')?.findings ?? 0
  const ready = repositories.reduce((sum, group) => sum + group.ready_reviews, 0)
  const areReady = ready === 1 || totals.reviews === 1 ? 'is ready' : 'are ready'
  return (
    <div className="grid-4">
      <NumberCard title="Reviews" value={totals.reviews} text={`of ${plural(totals.pull_requests, 'pull request')}`} />
      <NumberCard title="Findings" value={totals.findings} text={`${critical} of them critical`} />
      <NumberCard title="No problems" value={formatPercent(totals.ready_percent)}
        text={`${ready} of ${plural(totals.reviews, 'review')} ${areReady}`} />
      <NumberCard title="Tokens" value={formatTokens(totals.tokens)} text="for the published reviews" />
      <NumberCard title="To first review" value={formatDuration(medians.first_review_seconds)}
        text="median, from opening" />
      <NumberCard title="To merge" value={formatDuration(medians.merge_seconds)} text="median, from opening" />
      <NumberCard title="Review duration" value={formatDuration(medians.review_seconds)} text="median" />
      <WeeklyLimit />
    </div>
  )
}

function NumberCard({ title, value, text }: { title: string; value: ReactNode; text: ReactNode }) {
  const id = useId()
  return (
    <div className="card overview-number" role="group" aria-labelledby={id}>
      <span id={id} className="muted">{title}</span>
      <span className="value">{value}</span>
      <span className="small muted">{text}</span>
    </div>
  )
}

function WeeklyLimit() {
  const now = useNow()
  const { data, isPending } = useQuery(limitsQuery())
  if (isPending) {
    return <NumberCard title="Weekly limit" value={<Skeleton width="70%" height={34} />} text={<Skeleton width="60%" />} />
  }
  const toSubscription = (text: string) => <Link to="/subscription">{text}</Link>
  if (!data?.week) {
    return <NumberCard title="Weekly limit" value={NONE}
      text={toSubscription(data ? 'No data yet' : 'The data did not load')} />
  }
  const { percent, wasReset } = usedNow(data.week, now)
  const { resets_at: resetsAt } = data.week
  return (
    <NumberCard title="Weekly limit" value={formatPercent(percent)} text={toSubscription(
      resetsAt === null ? 'The reset time is not known'
        : wasReset ? 'New data comes with the next review' : `Resets ${formatReset(resetsAt, now)}`)} />
  )
}

function ReviewsPerDay({ statistics: { days, to: today } }: { statistics: Statistics }) {
  const isWeek = days.length <= 7
  const highest = Math.max(...days.map(({ reviews }) => reviews))
  const label = (day: string) => (day === today ? 'Today' : isWeek ? formatWeekday(day) : formatDay(day))
  // The bars of a long period have no place for their numbers.
  return (
    <Card title="Reviews per day" aside={days.length > 31 && `Up to ${highest} a day`}>
      <ColumnChart label="Reviews per day" highest={highest} height={145} dense={!isWeek} columns={
        days.map(({ day, reviews }) =>
          ({ key: day, label: label(day), value: reviews, text: String(reviews), isNow: day === today }))} />
    </Card>
  )
}

interface Share {
  name: string
  findings: number
  color?: string
}

/** Numbers of findings with a bar each. `whole` fills the bar. */
function FindingBars({ label, shares, whole, className = '' }:
  { label: string; shares: Share[]; whole: number; className?: string }) {
  return (
    <ul role="list" aria-label={label} className={`overview-bars ${className}`}>
      {shares.map(({ name, findings, color }) => (
        <li key={name}>
          <div className="between"><span>{name}</span><span className="mono">{findings}</span></div>
          <Bar percent={whole && 100 * findings / whole} color={color} />
        </li>
      ))}
    </ul>
  )
}

function Severities({ statistics: { severities, totals } }: { statistics: Statistics }) {
  return (
    <Card title="Findings by severity" className="overview-severity">
      <FindingBars label="Findings by severity" whole={totals.findings} shares={severities.map(({ name, findings }) =>
        ({ name: capitalize(name), findings, color: SEVERITY_COLORS[name] }))} />
    </Card>
  )
}

function Categories({ categories }: { categories: Statistics['categories'] }) {
  return (
    <Card title="Findings by category">
      {categories.length === 0 ? <p className="muted">No findings in this period</p> : (
        <FindingBars label="Findings by category" className="grid-2"
          whole={Math.max(...categories.map(({ findings }) => findings))}
          shares={categories.map(({ name, findings }) => ({ name: CATEGORIES[name] ?? capitalize(name), findings }))} />
      )}
    </Card>
  )
}

const GROUP_SORTS = {
  name: (group: ReviewGroup) => group.name,
  reviews: (group: ReviewGroup) => group.reviews,
  pull_requests: (group: ReviewGroup) => group.pull_requests,
  open_pull_requests: (group: ReviewGroup) => group.open_pull_requests,
  findings: (group: ReviewGroup) => group.findings,
  critical_findings: (group: ReviewGroup) => group.critical_findings,
  ready_reviews: (group: ReviewGroup) => group.ready_reviews,
}

/** The numbers of each repository or author. An author whose account was deleted has no name. A change of `filters`, the
 *  ones of the page, opens page 1. */
function Groups({ title, name, groups, filters }:
  { title: string; name: string; groups: ReviewGroup[]; filters: string }) {
  const { rows, sorting, pager } = useLocalList({
    rows: groups, sorts: GROUP_SORTS, first: { sort: 'reviews', direction: 'desc' }, resetOn: filters,
  })
  return (
    <Card flush title={title}>
      <Table label={title} rows={rows} rowKey={(group) => group.name ?? ''} sorting={sorting} columns={[
        { title: name, sort: 'name', cell: (group) => <span className="mono">{group.name ?? NONE}</span> },
        { title: 'Reviews', sort: 'reviews', number: true, cell: (group) => group.reviews },
        { title: 'Pull requests', sort: 'pull_requests', number: true, cell: (group) => group.pull_requests },
        { title: 'Open now', sort: 'open_pull_requests', number: true, cell: (group) => group.open_pull_requests },
        { title: 'Findings', sort: 'findings', number: true, cell: (group) => group.findings },
        { title: 'Critical', sort: 'critical_findings', number: true, cell: (group) => group.critical_findings },
        { title: 'Ready', sort: 'ready_reviews', number: true, cell: (group) => group.ready_reviews },
      ]} />
      <Pager {...pager} />
    </Card>
  )
}

function OverviewSkeleton() {
  return (
    <>
      <div className="grid-4"><CardSkeletons count={8} /></div>
      <div className="grid-wide">
        <Card>
          <Skeleton width="160px" height={20} />
          <div className="overview-chart-skeleton">
            {[120, 150, 100, 40, 56, 140, 90].map((height) => <Skeleton key={height} width="min(44px, 11%)" height={height} />)}
          </div>
        </Card>
        <Card className="overview-severity">
          <Skeleton width="160px" height={20} />
          <div className="overview-bars">
            <Skeleton height={22} /><Skeleton height={22} /><Skeleton height={22} />
          </div>
        </Card>
      </div>
    </>
  )
}
