/** The head of a page, cards, and the states of a section: placeholders, an error, nothing to show, data. */
import type { UseQueryResult } from '@tanstack/react-query'
import { useEffect, type ReactNode } from 'react'
import { Link } from 'react-router'
import { ApiError } from '../api/client'
import { Button } from './button'
import { Icon, type IconName } from './icon'

/** The title of the page, and its text and buttons. It stays while the data loads, so it stands above
 *  `SectionState`. */
export function PageHead({ title, text, children }: { title: string; text?: ReactNode; children?: ReactNode }) {
  useEffect(() => { document.title = `${title} · PR-Agent Ops` }, [title])
  return (
    <div className="page-head">
      <div>
        <h1>{title}</h1>
        {text && <p className="muted">{text}</p>}
      </div>
      {children && <div className="page-actions">{children}</div>}
    </div>
  )
}

/** The link above the title of a page to its list. */
export function BackLink({ to, children }: { to: string; children: ReactNode }) {
  return <Link to={to} className="back"><Icon name="back" />{children}</Link>
}

interface CardProps {
  title?: ReactNode
  /** stands at the right of the title */
  aside?: ReactNode
  /** The content reaches the edges, as a table does. */
  flush?: boolean
  className?: string
  children: ReactNode
}

export function Card({ title, aside, flush, className = '', children }: CardProps) {
  return (
    <section className={`card ${flush ? 'card-flush' : ''} ${className}`}>
      {title && <div className="card-head"><h2>{title}</h2>{aside && <div className="muted small">{aside}</div>}</div>}
      {children}
    </section>
  )
}

/** Says that there is nothing to show. `children` can hold one button. */
export function Empty({ icon, title, text, children }:
  { icon: IconName; title: string; text: ReactNode; children?: ReactNode }) {
  return (
    <section className="card empty">
      <Icon name={icon} />
      <h2>{title}</h2>
      <p className="muted">{text}</p>
      {children}
    </section>
  )
}

interface SectionProps<Data> {
  query: UseQueryResult<Data>
  /** the placeholders in the layout of the section */
  skeleton: ReactNode
  isEmpty?: (data: Data) => boolean
  /** shows in place of the data when `isEmpty` */
  empty?: ReactNode
  /** shows when the server answers 404 */
  missing?: ReactNode
  children: (data: Data) => ReactNode
}

/** Shows the state of a query. After a failed refresh the data stays with a message. Data of earlier filters stays, a
 *  little paler, until the new one is here. */
export function SectionState<Data>({ query, skeleton, isEmpty, empty, missing, children }: SectionProps<Data>) {
  const { data, error, isFetching, isPlaceholderData } = query
  const again = () => void query.refetch()
  if (missing !== undefined && error instanceof ApiError && error.status === 404) return missing
  if (data === undefined) {
    if (!error) return <div className="stack" role="status" aria-label="Loading">{skeleton}</div>
    return (
      <Empty icon="warning" title="The data did not load" text={error.message}>
        <Button tone="primary" icon="repeat" onClick={again}>Try again</Button>
      </Empty>
    )
  }
  return (
    <>
      {error && (
        <Notice icon="warning" action={<Button onClick={again} disabled={isFetching}>Try again</Button>}>
          <b>The data is not up to date</b> <span>{error.message}</span>
        </Notice>
      )}
      <div className={`stack ${isPlaceholderData ? 'old-data' : ''}`} aria-busy={isPlaceholderData}>
        {isEmpty?.(data) ? empty : children(data)}
      </div>
    </>
  )
}

/** A yellow line above the data. */
export function Notice({ icon, action, children }: { icon: IconName; action?: ReactNode; children: ReactNode }) {
  return <div className="notice" role="status"><Icon name={icon} /><p>{children}</p>{action}</div>
}

/** A grey bar in place of a text. `width` is a CSS length, `height` is in pixels. */
export function Skeleton({ width = '100%', height = 14 }: { width?: string; height?: number }) {
  return <div className="skeleton" style={{ width, height }} />
}

/** Placeholders for a card with a table. */
export function TableSkeleton({ rows = 6 }: { rows?: number }) {
  return (
    <Card flush>
      <div className="card-head"><Skeleton width="140px" height={20} /></div>
      {Array.from({ length: rows }, (_, row) => (
        <div className="skeleton-row" key={row}>
          <div><Skeleton width="45%" /><Skeleton width="80%" /></div>
          <Skeleton width="70%" />
          <Skeleton width="60%" height={22} />
          <Skeleton width="80%" />
        </div>
      ))}
    </Card>
  )
}

/** Placeholders for cards with a number. Put them into the grid of the page. */
export function CardSkeletons({ count }: { count: number }) {
  return Array.from({ length: count }, (_, card) => (
    <Card key={card} className="card-skeleton"><Skeleton width="50%" /><Skeleton width="70%" height={34} /><Skeleton width="60%" /></Card>
  ))
}
