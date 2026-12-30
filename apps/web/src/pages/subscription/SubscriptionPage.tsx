import { useQuery } from '@tanstack/react-query'
import { limitsQuery, statisticsQuery, statusQuery } from '../../api/queries'
import type { LimitWeek, LimitWindow, ReviewGroup, Statistics } from '../../api/types'
import { Badge } from '../../ui/badge'
import { Bar, ColumnChart } from '../../ui/chart'
import { formatAgo, formatDay, formatPercent, formatReset, formatTokens, NONE } from '../../ui/format'
import { LimitNotice, usedNow } from '../../ui/limit'
import { useLocalList } from '../../ui/local-list'
import { useNow } from '../../ui/now'
import { Pager } from '../../ui/pager'
import { Card, CardSkeletons, Empty, PageHead, SectionState, TableSkeleton } from '../../ui/section'
import { Table } from '../../ui/table'
import './subscription.css'

const WEEKS_IN_SIGHT = 8

export function SubscriptionPage() {
  const now = useNow()
  const { data: status } = useQuery(statusQuery())
  const limits = useQuery(limitsQuery())
  const tokens = useQuery(statisticsQuery({ days: 7 }))
  const reportedAt = limits.data?.reported_at
  return (
    <>
      <PageHead title="Subscription" text="Limits of the Claude subscription that the reviewer uses.">
        {reportedAt && <span className="small muted">Updated {formatAgo(reportedAt, now)}</span>}
      </PageHead>
      <LimitNotice hold={status?.hold ?? null} waiting={status?.waiting ?? 0} now={now} />
      <SectionState query={limits} isEmpty={(data) => !data.five_hour && !data.week}
        skeleton={<><div className="grid-2"><CardSkeletons count={2} /></div><TableSkeleton rows={4} /></>}
        empty={<Empty icon="subscription" title="No limit data yet"
          text="The limits show up after the first review." />}>
        {({ five_hour: fiveHour, week, weeks }) => (
          <>
            <div className="grid-2">
              <LimitCard title="5-hour window" limit={fiveHour} now={now} />
              <LimitCard title="Week" limit={week} now={now} />
            </div>
            <WeekChart weeks={weeks} now={now} />
            <SectionState query={tokens} skeleton={<TableSkeleton rows={4} />}>
              {(statistics) => <TokenTable statistics={statistics} />}
            </SectionState>
          </>
        )}
      </SectionState>
    </>
  )
}

function LimitCard({ title, limit, now }: { title: string; limit: LimitWindow | null; now: number }) {
  if (!limit) {
    return <Card title={title}><span className="value">{NONE}</span><p className="muted">No data yet</p></Card>
  }
  const { percent, wasReset } = usedNow(limit, now)
  const isUsedUp = percent >= 100
  const reset = limit.resets_at && formatReset(limit.resets_at, now)
  return (
    <Card title={title}
      aside={<Badge tone={isUsedUp ? 'warning' : 'ok'}>{isUsedUp ? 'Used up' : `${100 - percent}% left`}</Badge>}>
      <div className="subscription-used">
        <span className="value">{formatPercent(percent)}</span><span className="muted">used</span>
      </div>
      <Bar percent={percent} height={12} isFull={isUsedUp} />
      <p className="muted">
        {!reset ? 'The reset time is not known'
          : wasReset ? `Reset ${reset}. New data comes with the next review.` : `Resets ${reset}`}
      </p>
    </Card>
  )
}

function WeekChart({ weeks, now }: { weeks: LimitWeek[]; now: number }) {
  const columns = weeks.map(({ starts_at, resets_at, used_percent }) => {
    const isNow = Date.parse(resets_at) > now
    return {
      key: resets_at, label: isNow ? 'Now' : formatDay(starts_at), value: used_percent,
      text: formatPercent(used_percent), isNow, isFull: used_percent >= 100,
    }
  })
  const usedUp = columns.filter(({ isFull, isNow }) => isFull && !isNow).map(({ label }) => label)
  if (columns.length === 0) return <Card title="Used per week"><p className="muted">No data yet</p></Card>
  return (
    <Card title="Used per week" aside="Each bar is a week and starts on the day shown">
      <ColumnChart label="Used per week" columns={columns} highest={100} height={185} inSight={WEEKS_IN_SIGHT} />
      <p className="small muted">
        {usedUp.length > 0 && <><span>{usedUpText(usedUp)}</span> </>}
        Other work with the same subscription counts too.
      </p>
    </Card>
  )
}

/** "In the weeks of 5 Nov, 19 Nov and 10 Dec the limit was used up." */
function usedUpText(days: string[]): string {
  const last = days.at(-1)!
  if (days.length === 1) return `In the week of ${last} the limit was used up.`
  return `In the weeks of ${days.slice(0, -1).join(', ')} and ${last} the limit was used up.`
}

type TokenRow = Pick<ReviewGroup, 'reviews' | 'tokens' | 'tokens_per_review'> & { name: string | null; isSum?: true }

const TOKEN_SORTS = {
  name: ({ name }: TokenRow) => name,
  reviews: ({ reviews }: TokenRow) => reviews,
  tokens: ({ tokens }: TokenRow) => tokens,
  per_review: (row: TokenRow) => row.tokens_per_review,
}

function TokenTable({ statistics: { repositories, totals } }: { statistics: Statistics }) {
  const title = 'Tokens of the reviews, 7 days'
  const { rows, sorting, pager } = useLocalList<TokenRow>({
    rows: repositories.filter(({ reviews }) => reviews > 0), // the others only have an open pull request
    sorts: TOKEN_SORTS, first: { sort: 'tokens', direction: 'desc' },
  })
  return (
    <Card flush title={title}>
      <Table label={title} rows={rows} rowKey={({ name }) => name ?? ''} sorting={sorting}
        sum={{ ...totals, name: 'All', isSum: true }} columns={[
          { title: 'Repository', sort: 'name', cell: ({ name, isSum }) => (
            isSum ? <b>{name}</b> : <span className="mono">{name ?? NONE}</span>
          ) },
          { title: 'Reviews', sort: 'reviews', number: true, cell: ({ reviews }) => reviews },
          { title: 'Tokens', sort: 'tokens', number: true, cell: ({ tokens }) => formatTokens(tokens) },
          { title: 'Per review', sort: 'per_review', number: true, cell: (row) => formatTokens(row.tokens_per_review) },
        ]} />
      <Pager {...pager} />
    </Card>
  )
}
