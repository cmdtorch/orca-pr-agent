import { useEffect, useEffectEvent, useLayoutEffect, useRef, useState } from 'react'
import { useLocation, useSearchParams } from 'react-router'

export const WRONG_PERIOD = 'The first day is after the last day'

/** The server refuses a longer search. */
export const LONGEST_SEARCH = 200

export type Direction = 'asc' | 'desc'

/** The column of a list to sort by, with the name that its `Column` has in `sort`. */
export interface Order<Key extends string = string> {
  sort: Key
  direction: Direction
}

/** The order of a list, for `<Table sorting={...} />`. */
export interface Sorting {
  order: Order
  onSort: (order: Order) => void
}

/** The filters of a list and its page. */
export interface Filters<Name extends string = string> {
  /** What the fields show, always texts. The value of `search` has no spaces at its ends. */
  values: Record<Name, string>
  page: number
  /** The filters and the page for the request. While the days `from` and `to` are in the wrong order it stays as it was,
   *  so the list stays too, and `wrongPeriod` has the text for the field "From". */
  asked: Record<Name, string> & { page: number }
  wrongPeriod: string | undefined
  /** One of the filters has a value. */
  isFiltered: boolean
  /** `set({ state: 'failed' })` changes some of the filters and opens page 1. */
  set: (changed: Partial<Record<Name, string>>) => void
  setPage: (page: number) => void
  /** Opens page 1 without a step for the button "Back" of the browser. */
  openFirstPage: () => void
  /** Empties all filters. The sorting stays. */
  clear: () => void
  /** For `<SearchField {...filters.search} />`, when `search` is one of the names. */
  search: { value: string; onChange: (search: string) => void; clears: number }
}

/** Filters of a list that can be sorted. `asked` has the order too, also when it is the first one. */
export interface SortedFilters<Name extends string, Key extends string> extends Filters<Name> {
  asked: Filters<Name>['asked'] & Order<Key>
  sorting: Sorting
}

interface SortOptions<Key extends string> {
  /** every column to sort by. Another one in the address does not count. */
  sorts: readonly Key[]
  /** the order before a press. The address does not name it. */
  first: Order<NoInfer<Key>>
}

/** The filters, the sorting and the page of a list, as a part of the address. Empty ones are left out. */
export function useFilters<Name extends string>(names: readonly Name[]): Filters<Name>
export function useFilters<Name extends string, Key extends string>(
  names: readonly Name[], options: SortOptions<Key>): SortedFilters<Name, Key>
export function useFilters(names: readonly string[], options?: SortOptions<string>): Filters & { sorting?: Sorting } {
  const [params, write] = useAddress()
  const [clears, setClears] = useState(0)
  const values = Object.fromEntries(names.map((name) => [name, valueOf(name, params)]))
  const { from = '', to = '' } = values
  const wrongPeriod = from && to && from > to ? WRONG_PERIOD : undefined
  const page = pageOf(params)
  const order = options && orderOf(params, options)

  const next: Filters['asked'] = Object.assign({ page }, values, wrongPeriod && { from: '', to: '' }, order)
  const [asked, setAsked] = useState(next)
  if (!wrongPeriod && JSON.stringify(next) !== JSON.stringify(asked)) setAsked(next)

  const set = (changed: Partial<Record<string, string>>) => write({ ...changed, page: '' }, true)
  return {
    values,
    page,
    asked: wrongPeriod ? asked : next,
    wrongPeriod,
    isFiltered: names.some((name) => values[name] !== ''),
    set,
    setPage: (page) => write({ page: page > 1 ? String(page) : '' }, false),
    openFirstPage: () => set({}),
    clear: () => {
      setClears(clears + 1)
      set(Object.fromEntries(names.map((name) => [name, ''])))
    },
    search: { value: values.search ?? '', onChange: (search) => set({ search }), clears },
    ...(order && {
      sorting: {
        order,
        onSort: ({ sort, direction }) => {
          const isFirst = sort === options.first.sort && direction === options.first.direction
          set(isFirst ? { sort: '', direction: '' } : { sort, direction })
        },
      },
    }),
  }
}

/** Shows page 1 when the page exists no more, for example because its last entry left the list. `query` is the query of
 *  a list that the server gives page by page. */
export function useExistingPage(
  { page, openFirstPage }: Pick<Filters, 'page' | 'openFirstPage'>,
  { data, isPlaceholderData }: { data: { total: number } | undefined; isPlaceholderData: boolean },
  size: number,
): void {
  // The data of other filters says nothing about this page.
  const isGone = !isPlaceholderData && data !== undefined && data.total > 0 && page > Math.ceil(data.total / size)
  const open = useEffectEvent(openFirstPage)
  useEffect(() => {
    if (isGone) open()
  }, [isGone])
}

type Write = (changed: Partial<Record<string, string>>, replace: boolean) => void

/** The values in the address, and a function that changes some of them. The router shows a new address a moment later.
 *  A second change in this moment goes on from the first one. */
function useAddress(): [URLSearchParams, Write] {
  const [params, setParams] = useSearchParams()
  const location = useLocation()
  const coming = useRef<URLSearchParams>(null)
  useLayoutEffect(() => { coming.current = null }, [location])
  const write: Write = (changed, replace) => {
    const next = new URLSearchParams(coming.current ?? params)
    for (const [name, value] of Object.entries(changed)) {
      if (value) next.set(name, value)
      else next.delete(name)
    }
    coming.current = next
    setParams(next, { replace })
  }
  return [params, write]
}

function orderOf<Key extends string>(params: URLSearchParams, { sorts, first }: SortOptions<Key>): Order<Key> {
  const sort = sorts.find((name) => name === params.get('sort'))
  const direction = params.get('direction')
  return sort !== undefined && (direction === 'asc' || direction === 'desc') ? { sort, direction } : first
}

function valueOf(name: string, params: URLSearchParams): string {
  const value = params.get(name) ?? ''
  if (name === 'search') return value.trim().slice(0, LONGEST_SEARCH).trimEnd()
  return (name === 'from' || name === 'to') && !isDay(value) ? '' : value
}

function isDay(value: string): boolean {
  const date = new Date(`${value}T00:00:00Z`)
  return /^\d{4}-\d{2}-\d{2}$/.test(value) && !isNaN(date.getTime()) && date.toISOString().startsWith(value)
}

function pageOf(params: URLSearchParams): number {
  const page = params.get('page') ?? ''
  return /^[1-9]\d{0,8}$/.test(page) ? Number(page) : 1
}
