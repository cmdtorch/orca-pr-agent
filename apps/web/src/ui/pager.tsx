import { Button } from './button'

interface PagerProps {
  /** from 1 */
  page: number
  /** entries on one page */
  size: number
  /** entries on all pages */
  total: number
  onPage: (page: number) => void
}

/** "51–100 of 112" with "Previous" and "Next", at the end of a `<Card flush>`. It draws nothing for one page. */
export function Pager({ page, size, total, onPage }: PagerProps) {
  if (total <= size) return null
  const first = (page - 1) * size + 1
  const last = Math.min(page * size, total)
  return (
    <div className="pager">
      <span className="muted small">{first > last ? '0' : `${first}–${last}`} of {total}</span>
      <div className="row">
        <Button disabled={page <= 1} onClick={() => onPage(Math.max(1, Math.min(page - 1, Math.ceil(total / size))))}>
          Previous
        </Button>
        <Button disabled={last >= total} onClick={() => onPage(page + 1)}>Next</Button>
      </div>
    </div>
  )
}
