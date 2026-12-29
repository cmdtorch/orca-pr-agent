import { useState } from 'react'
import { useSearchParams } from 'react-router'

export const WRONG_PERIOD = 'The first day is after the last day'

/** Filters that are a part of the address. Empty ones are left out.
 *
 *  - `values`: what the fields show, always texts. `set({ state: 'failed' })` changes some of them and opens page 1.
 *  - `page`, `setPage`: the page of the list.
 *  - `asked`: the filters and the page for the request. While the days `from` and `to` are in the wrong order it stays
 *    as it was, so the list stays too, and `wrongPeriod` has the text for the field "From".
 *  - `clear()` empties all filters. `isFiltered`: one of them has a value. */
export function useFilters<Name extends string>(names: readonly Name[]) {
  const [params, setParams] = useSearchParams()
  const values = Object.fromEntries(names.map((name) => [name, valueOf(name, params)])) as Record<Name, string>
  const { from = '', to = '' } = values as { from?: string; to?: string }
  const wrongPeriod = from && to && from > to ? WRONG_PERIOD : undefined
  const page = pageOf(params)

  const next = wrongPeriod ? { ...values, from: '', to: '', page } : { ...values, page }
  const [asked, setAsked] = useState(next)
  if (!wrongPeriod && JSON.stringify(next) !== JSON.stringify(asked)) setAsked(next)

  const write = (changed: Partial<Record<string, string>>, replace: boolean) =>
    setParams((params) => {
      for (const [name, value] of Object.entries(changed)) {
        if (value) params.set(name, value)
        else params.delete(name)
      }
      return params
    }, { replace })

  return {
    values,
    page,
    asked: wrongPeriod ? asked : next,
    wrongPeriod,
    isFiltered: names.some((name) => values[name] !== ''),
    set: (changed: Partial<Record<Name, string>>) => write({ ...changed, page: '' }, true),
    setPage: (page: number) => write({ page: page > 1 ? String(page) : '' }, false),
    clear: () => write(Object.fromEntries([...names, 'page'].map((name) => [name, ''])), true),
  }
}

function valueOf(name: string, params: URLSearchParams): string {
  const value = params.get(name) ?? ''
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
