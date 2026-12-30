import { useQuery } from '@tanstack/react-query'
import { useLocation } from 'react-router'
import { reviewsQuery } from '../../api/queries'
import type { ReviewEntry, ReviewSort, ReviewState } from '../../api/types'
import { StateBadge, VerdictBadge } from '../../ui/badge'
import { Button } from '../../ui/button'
import { AuthorFilter, DateField, RepositoryFilter, SearchField, SelectField } from '../../ui/fields'
import { useExistingPage, useFilters, type Sorting } from '../../ui/filters'
import { capitalize, formatTime, formatTokens, NONE, plural } from '../../ui/format'
import { useNow } from '../../ui/now'
import { Pager } from '../../ui/pager'
import { PullRequestName } from '../../ui/pull-request'
import { Card, Empty, PageHead, SectionState, TableSkeleton } from '../../ui/section'
import { Table } from '../../ui/table'
import './reviews.css'

const ON_PAGE = 50
const STATES: ReviewState[] = ['waiting', 'running', 'done', 'failed', 'cancelled']
const SORTS: ReviewSort[] = ['pull_request', 'author', 'queued_at', 'findings', 'reviews', 'tokens']

export function ReviewsPage() {
  const filters = useFilters(['search', 'repository', 'author', 'state', 'from', 'to'],
    { sorts: SORTS, first: { sort: 'queued_at', direction: 'desc' } })
  const { values, set } = filters
  const query = useQuery(reviewsQuery(filters.asked))
  useExistingPage(filters, query, ON_PAGE)
  return (
    <>
      <PageHead title="Reviews" text="One row for each pull request, with its last review." />
      <div className="filters">
        <SearchField {...filters.search} placeholder="Title or number" />
        <RepositoryFilter value={values.repository} onChange={(repository) => set({ repository })} />
        <AuthorFilter value={values.author} onChange={(author) => set({ author })} />
        <SelectField label="State of the last review" all="All states" value={values.state} onChange={(state) => set({ state })}
          options={STATES.map((state) => ({ value: state, text: capitalize(state) }))} />
        <DateField label="Last review from" value={values.from} onChange={(from) => set({ from })}
          error={filters.wrongPeriod} />
        <DateField label="To" value={values.to} onChange={(to) => set({ to })} />
      </div>
      <SectionState query={query} skeleton={<TableSkeleton />} isEmpty={({ total }) => total === 0}
        empty={filters.isFiltered ? (
          <Empty icon="reviews" title="No reviews found" text="No review matches these filters.">
            <Button onClick={filters.clear}>Clear filters</Button>
          </Empty>
        ) : <Empty icon="reviews" title="No reviews found" text="The bot has no review yet." />}>
        {({ total, pull_requests }) => (
          <Card flush title={plural(total, 'pull request')}>
            <ReviewTable reviews={pull_requests} sorting={filters.sorting} />
            <Pager page={filters.page} size={ON_PAGE} total={total} onPage={filters.setPage} />
          </Card>
        )}
      </SectionState>
    </>
  )
}

function ReviewTable({ reviews, sorting }: { reviews: ReviewEntry[]; sorting: Sorting }) {
  const now = useNow()
  const { search } = useLocation()
  return (
    <Table label="Reviews" rows={reviews} rowKey={({ review_id }) => review_id} sorting={sorting} columns={[
      // The page of the review leads back to the list with these filters.
      { title: 'Pull request', sort: 'pull_request', cell: (review) => (
        <PullRequestName repository={review.repository} number={review.number} title={review.title}
          to={`/reviews/${review.review_id}`} state={{ search }} />
      ) },
      { title: 'Author', sort: 'author', cell: ({ author }) => author ?? NONE },
      { title: 'Last review', sort: 'queued_at', first: 'desc', cell: ({ queued_at }) => formatTime(queued_at, now) },
      { title: 'State', cell: ({ state }) => <StateBadge state={state} /> },
      { title: 'Verdict', cell: ({ verdict }) => <VerdictBadge verdict={verdict} /> },
      { title: 'Risk', cell: ({ risk }) => (risk ? capitalize(risk) : NONE) },
      { title: 'Findings', sort: 'findings', number: true, cell: (review) => <FindingsNow review={review} /> },
      { title: 'Reviews', sort: 'reviews', number: true, cell: ({ reviews }) => reviews },
      { title: 'Tokens', sort: 'tokens', number: true, cell: ({ tokens }) => formatTokens(tokens) },
    ]} />
  )
}

/** "7 → 3": the findings of the verdict before, and of the last one. */
function FindingsNow({ review: { findings, findings_before } }: { review: ReviewEntry }) {
  if (findings === null) return NONE
  if (findings_before === null) return findings
  return <span className="review-change"><span className="muted">{findings_before} →</span> {findings}</span>
}
