import { useQuery } from '@tanstack/react-query'
import { useLocation } from 'react-router'
import { reviewsQuery } from '../../api/queries'
import type { ReviewEntry, ReviewState } from '../../api/types'
import { StateBadge, VerdictBadge } from '../../ui/badge'
import { Button } from '../../ui/button'
import { AuthorFilter, DateField, RepositoryFilter, SelectField } from '../../ui/fields'
import { useFilters } from '../../ui/filters'
import { capitalize, formatTime, formatTokens, NONE, plural } from '../../ui/format'
import { useNow } from '../../ui/now'
import { Pager } from '../../ui/pager'
import { PullRequestName } from '../../ui/pull-request'
import { Card, Empty, PageHead, SectionState, TableSkeleton } from '../../ui/section'
import { Table } from '../../ui/table'

const ON_PAGE = 50
const STATES: ReviewState[] = ['waiting', 'running', 'done', 'failed', 'cancelled']

export function ReviewsPage() {
  const filters = useFilters(['repository', 'author', 'state', 'from', 'to'])
  const { values, set } = filters
  const query = useQuery(reviewsQuery(filters.asked))
  return (
    <>
      <PageHead title="Reviews" text="Every review, the newest first." />
      <div className="filters">
        <RepositoryFilter value={values.repository} onChange={(repository) => set({ repository })} />
        <AuthorFilter value={values.author} onChange={(author) => set({ author })} />
        <SelectField label="State" all="All states" value={values.state} onChange={(state) => set({ state })}
          options={STATES.map((state) => ({ value: state, text: capitalize(state) }))} />
        <DateField label="From" value={values.from} onChange={(from) => set({ from })} error={filters.wrongPeriod} />
        <DateField label="To" value={values.to} onChange={(to) => set({ to })} />
      </div>
      <SectionState query={query} skeleton={<TableSkeleton />} isEmpty={({ total }) => total === 0}
        empty={filters.isFiltered ? (
          <Empty icon="reviews" title="No reviews found" text="No review matches these filters.">
            <Button onClick={filters.clear}>Clear filters</Button>
          </Empty>
        ) : <Empty icon="reviews" title="No reviews found" text="The bot has no review yet." />}>
        {({ total, reviews }) => (
          <Card flush title={plural(total, 'review')}>
            <ReviewTable reviews={reviews} />
            <Pager page={filters.page} size={ON_PAGE} total={total} onPage={filters.setPage} />
          </Card>
        )}
      </SectionState>
    </>
  )
}

function ReviewTable({ reviews }: { reviews: ReviewEntry[] }) {
  const now = useNow()
  const { search } = useLocation()
  return (
    <Table label="Reviews" rows={reviews} rowKey={({ id }) => id} columns={[
      // The page of the review leads back to the list with these filters.
      { title: 'Pull request', cell: (review) => (
        <PullRequestName repository={review.repository} number={review.number} title={review.title}
          to={`/reviews/${review.id}`} state={{ search }} />
      ) },
      { title: 'Author', cell: ({ author }) => author ?? NONE },
      { title: 'Came in', cell: ({ queued_at }) => formatTime(queued_at, now) },
      { title: 'State', cell: ({ state }) => <StateBadge state={state} /> },
      { title: 'Verdict', cell: ({ verdict }) => <VerdictBadge verdict={verdict} /> },
      { title: 'Risk', cell: ({ risk }) => (risk ? capitalize(risk) : NONE) },
      { title: 'Findings', number: true, cell: ({ verdict, findings }) => (verdict ? findings : NONE) },
      { title: 'Tokens', number: true, cell: ({ tokens }) => formatTokens(tokens) },
    ]} />
  )
}
