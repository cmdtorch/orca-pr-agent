import { useState } from 'react'
import { useExistingPage, type Filters, type Order, type Sorting } from './filters'

type Value = string | number
/** What a column is sorted by. Several values: the next one counts when the ones before are equal. null comes last in both
 *  directions. */
export type SortValue = Value | null | undefined | readonly Value[]

interface LocalListOptions<Row> {
  /** undefined: the list is not here yet */
  rows: readonly Row[] | undefined
  /** entries on one page */
  size?: number
  /** The value of each column to sort by. Without it the entries keep their order. */
  sorts?: Record<string, (row: Row) => SortValue>
  /** Keeps the search, the sorting and the page in the address. Without it they are in the page, for several lists on one
   *  page. */
  filters?: Pick<Filters, 'page' | 'setPage' | 'openFirstPage'> & { values: Partial<Record<string, string>>; sorting?: Sorting }
  /** the order before a press, when there are no `filters` */
  first?: Order
  /** the texts in which the search looks */
  searched?: (row: Row) => string | readonly string[]
  /** says whether the entry matches the other filters */
  matches?: (row: Row) => boolean
  /** A change of this text opens page 1: the filters of a page whose lists have no `filters` of their own. */
  resetOn?: string
}

/** Searches, sorts and cuts a list that the browser has in full.
 *
 *  - `rows`: the entries of the page. `total`: the entries on all pages that match.
 *  - `sorting` is for `Table`, and `pager` for `<Pager {...list.pager} />`. */
export function useLocalList<Row>(
  { rows, size = 50, sorts = {}, filters, first, searched, matches, resetOn = '' }: LocalListOptions<Row>,
) {
  const [own, setOwn] = useState({ order: first, page: 1, resetOn })
  if (own.resetOn !== resetOn) setOwn({ ...own, page: 1, resetOn })
  const ownSorting = own.order && { order: own.order, onSort: (order: Order) => setOwn({ ...own, order, page: 1 }) }

  const sorting: Sorting | undefined = filters ? filters.sorting : ownSorting
  const setPage = filters ? filters.setPage : (page: number) => setOwn({ ...own, page })
  const openFirstPage = filters ? filters.openFirstPage : () => setPage(1)
  const askedPage = filters ? filters.page : own.page

  const search = filters?.values.search?.toLowerCase()
  const found = (rows ?? []).filter((row) =>
    (!search || [searched?.(row) ?? []].flat().some((text) => text.toLowerCase().includes(search)))
    && (matches?.(row) ?? true))
  const total = found.length
  const valueOf = sorting && sorts[sorting.order.sort]
  const sorted = valueOf ? sortBy(found, valueOf, sorting.order.direction === 'desc') : found

  useExistingPage({ page: askedPage, openFirstPage }, { data: rows && { total }, isPlaceholderData: false }, size)
  const page = (askedPage - 1) * size < total ? askedPage : 1
  return {
    rows: sorted.slice((page - 1) * size, page * size),
    total,
    sorting,
    pager: { page, size, total, onPage: setPage },
  }
}

const TEXTS = new Intl.Collator('en', { sensitivity: 'base' })

/** Equal entries keep their order. */
function sortBy<Row>(rows: readonly Row[], valueOf: (row: Row) => SortValue, isDescending: boolean): Row[] {
  return rows.map((row) => ({ row, value: valueOf(row) })).sort((one, other) => {
    if (one.value == null || other.value == null) return Number(one.value == null) - Number(other.value == null)
    return isDescending ? compare(other.value, one.value) : compare(one.value, other.value)
  }).map(({ row }) => row)
}

function compare(one: Value | readonly Value[], other: Value | readonly Value[]): number {
  const others = [other].flat()
  for (const [index, value] of [one].flat().entries()) {
    const against = others[index]!
    const difference = typeof value === 'number' && typeof against === 'number'
      ? value - against : TEXTS.compare(String(value), String(against))
    if (difference) return difference
  }
  return 0
}
