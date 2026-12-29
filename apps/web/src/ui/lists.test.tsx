import { fireEvent, screen, within } from '@testing-library/react'
import { useLocation } from 'react-router'
import { expect, test } from 'vitest'
import type { Hold } from '../api/types'
import { show } from '../test/render'
import { DateField, SelectField } from './fields'
import { useFilters } from './filters'
import { LimitNotice } from './limit'
import { Pager } from './pager'
import { Table } from './table'

function List() {
  const filters = useFilters(['repository', 'from', 'to'])
  return (
    <>
      <SelectField label="Repository" all="All repositories" options={['a/b', 'c/d']} value={filters.values.repository}
        onChange={(repository) => filters.set({ repository })} />
      <DateField label="From" value={filters.values.from} onChange={(from) => filters.set({ from })}
        error={filters.wrongPeriod} />
      <DateField label="To" value={filters.values.to} onChange={(to) => filters.set({ to })} />
      <button onClick={filters.clear}>Clear filters</button>
      <Pager page={filters.page} size={50} total={112} onPage={filters.setPage} />
      <output>{JSON.stringify(filters.asked)}</output>
      <i data-testid="address">{useLocation().search}</i>
    </>
  )
}

const asked = () => JSON.parse(screen.getByRole('status').textContent) as unknown
const address = () => screen.getByTestId('address').textContent

test('the filters and the page are in the address', async () => {
  const { user } = show(<List />, '/reviews?repository=a%2Fb&page=3')
  expect(screen.getByLabelText('Repository')).toHaveValue('a/b')
  expect(asked()).toEqual({ repository: 'a/b', from: '', to: '', page: 3 })
  expect(screen.getByText('101–112 of 112')).toBeVisible()
  expect(screen.getByRole('button', { name: 'Next' })).toBeDisabled()
  await user.click(screen.getByRole('button', { name: 'Previous' }))
  expect(address()).toBe('?repository=a%2Fb&page=2')
  await user.selectOptions(screen.getByLabelText('Repository'), 'c/d')
  expect(address()).toBe('?repository=c%2Fd')
  expect(screen.getByText('1–50 of 112')).toBeVisible()
  expect(screen.getByRole('button', { name: 'Previous' })).toBeDisabled()
  await user.click(screen.getByRole('button', { name: 'Clear filters' }))
  expect(address()).toBe('')
  expect(screen.getByLabelText('Repository')).toHaveDisplayValue('All repositories')
})

test('a wrong period is not asked for', () => {
  show(<List />, '/reviews?from=2026-12-20&to=2026-12-23')
  fireEvent.change(screen.getByLabelText('From'), { target: { value: '2026-12-24' } })
  expect(screen.getByLabelText('From')).toHaveAccessibleDescription('The first day is after the last day')
  expect(asked()).toEqual({ repository: '', from: '2026-12-20', to: '2026-12-23', page: 1 })
  fireEvent.change(screen.getByLabelText('To'), { target: { value: '2026-12-24' } })
  expect(screen.getByLabelText('From')).not.toHaveAccessibleDescription()
  expect(asked()).toEqual({ repository: '', from: '2026-12-24', to: '2026-12-24', page: 1 })
})

test('values in the address that cannot be true do not count', () => {
  show(<List />, '/reviews?from=yesterday&to=2026-02-31&page=-1')
  expect(asked()).toEqual({ repository: '', from: '', to: '', page: 1 })
})

test('a page after the last one leads back to the last one', async () => {
  const { user } = show(<List />, '/reviews?page=9')
  expect(screen.getByText('0 of 112')).toBeVisible()
  await user.click(screen.getByRole('button', { name: 'Previous' }))
  expect(screen.getByText('101–112 of 112')).toBeVisible()
})

test('a filter offers its value also when the choices do not have it', () => {
  show(<List />, '/reviews?repository=old%2Fone')
  expect(screen.getByLabelText('Repository')).toHaveDisplayValue('old/one')
})

test('a table has the name of each value in its cell', () => {
  show(<Table label="Authors" rows={[{ login: 'anna', reviews: 3 }]} rowKey={(row) => row.login} columns={[
    { title: 'Author', cell: (row) => row.login },
    { title: 'Reviews', number: true, cell: (row) => row.reviews },
    { title: '', cell: () => <button>Open</button> },
  ]} />)
  const row = within(screen.getByRole('table', { name: 'Authors' })).getByRole('row', { name: /anna/ })
  const cells = within(row).getAllByRole('cell')
  expect(cells.map((cell) => [cell.dataset.label, cell.textContent])).toEqual([
    ['Author', 'anna'], ['Reviews', '3'], [undefined, 'Open'],
  ])
})

const NOW = Date.parse('2026-12-29T12:04:00Z')
const THURSDAY = '2026-12-31T09:00:00Z'
const END = 'The queue goes on by itself'
test.each<[Hold | null, number, string | null]>([
  [{ limits: ['week'], until: THURSDAY }, 4,
    `The weekly limit of the subscription is used up. 4 reviews wait. ${END} on Thu 31 Dec at 09:00.`],
  [{ limits: ['five_hour'], until: '2026-12-29T14:00:00Z' }, 1,
    `The 5-hour limit of the subscription is used up. 1 review waits. ${END} today at 14:00.`],
  [{ limits: ['five_hour', 'week'], until: THURSDAY }, 0,
    `The 5-hour and the weekly limit of the subscription are used up. No review waits. ${END} on Thu 31 Dec at 09:00.`],
  [{ limits: ['other'], until: null }, 4,
    `A limit of the subscription is used up. 4 reviews wait. ${END} when the limit resets.`],
  [{ limits: ['week'], until: '2026-12-29T12:04:00Z' }, 4, null],
  [null, 4, null],
])('the notice about the limit %j', (hold, waiting, text) => {
  show(<LimitNotice hold={hold} waiting={waiting} now={NOW} />)
  if (text === null) expect(screen.queryByRole('status')).not.toBeInTheDocument()
  else expect(screen.getByRole('status')).toHaveTextContent(text)
})
