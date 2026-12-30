import { screen } from '@testing-library/react'
import { expect, test } from 'vitest'
import { page, userEvent } from 'vitest/browser'
import { show } from '../test/render'
import { Button } from './button'
import { useLocalList } from './local-list'
import { Card } from './section'
import './styles.css'
import { Table } from './table'

const long = 'a-name-without-a-place-for-a-break-'.repeat(6)

test('a row of a table is a block with the name of each value on a phone', async () => {
  await page.viewport(390, 844)
  show(
    <Card flush title="Waiting">
      <Table label="Waiting" rows={[{ id: 1 }]} rowKey={(row) => row.id} columns={[
        { title: 'Pull request', cell: () => long },
        { title: 'Attempts', number: true, cell: () => '0 of 3' },
        { title: '', cell: () => <><Button>Move to front</Button><Button tone="danger">Cancel</Button></> },
      ]} />
    </Card>,
  )
  const [name, attempts, actions] = screen.getAllByRole('cell')
  expect(getComputedStyle(name!, '::before').content).toBe('"Pull request"')
  expect(getComputedStyle(attempts!, '::before').content).toBe('"Attempts"')
  expect(attempts!.getBoundingClientRect().top).toBeGreaterThanOrEqual(name!.getBoundingClientRect().bottom)
  expect(actions!.getBoundingClientRect().top).toBeGreaterThanOrEqual(attempts!.getBoundingClientRect().bottom)
  expect(getComputedStyle(attempts!).textAlign).toBe('left')
  for (const button of screen.getAllByRole('button')) {
    expect(button).toBeVisible()
    expect(button.getBoundingClientRect().right).toBeLessThanOrEqual(390)
  }
  expect(document.documentElement.scrollWidth).toBe(390)
})

const ROWS = [
  { name: `few-${long}`, tokens: 1, at: '2026-12-29T10:00:00Z' },
  { name: `many-${long}`, tokens: 9, at: '2026-12-27T10:00:00Z' },
  { name: `some-${long}`, tokens: 5, at: '2026-12-28T10:00:00Z' },
]

function Sorted() {
  const list = useLocalList({
    rows: ROWS, first: { sort: 'at', direction: 'desc' },
    sorts: { name: ({ name }) => name, tokens: ({ tokens }) => tokens, at: ({ at }) => at },
  })
  return (
    <Card flush title="Reviews">
      <Table label="Reviews" rows={list.rows} rowKey={({ name }) => name} sorting={list.sorting} columns={[
        { title: 'Pull request', sort: 'name', cell: ({ name }) => name },
        { title: 'State', cell: () => 'Done' },
        { title: 'Tokens', sort: 'tokens', number: true, cell: ({ tokens }) => tokens },
        { title: 'Last review', sort: 'at', first: 'desc', cell: ({ at }) => at },
      ]} />
    </Card>
  )
}

const order = () => screen.getAllByRole('row').slice(1).map((row) => /few|many|some/.exec(row.textContent)![0])

// @scenario list-controls :: Sort another list on a phone
test('"Sort by" stands in the place of the titles on a phone', async () => {
  await page.viewport(1200, 844)
  show(<Sorted />)
  const titles = screen.getAllByRole('button').map((button) => button.textContent)
  expect(titles).toEqual(['Pull request', 'Tokens', 'Last review'])
  expect(screen.queryByRole('combobox')).not.toBeInTheDocument()

  await page.viewport(390, 844)
  const field = screen.getByRole<HTMLSelectElement>('combobox', { name: 'Sort by' })
  expect(field).toBeVisible()
  expect([...field.options].map(({ text }) => text)).toEqual(titles)
  expect(field).toHaveDisplayValue('Last review')
  const direction = () => screen.getByRole('button') // the only one: the titles cannot be pressed
  expect(direction()).toHaveAccessibleName('Direction: descending')
  expect(order()).toEqual(['few', 'some', 'many'])
  expect(screen.getByRole('columnheader', { name: 'Last review' })).toHaveAttribute('aria-sort', 'descending')

  await userEvent.selectOptions(field, 'Tokens')
  expect(order()).toEqual(['many', 'some', 'few'])
  await userEvent.click(direction())
  expect(order()).toEqual(['few', 'some', 'many'])
  expect(direction()).toHaveAccessibleName('Direction: ascending')
  await userEvent.selectOptions(field, 'Pull request')
  expect(order()).toEqual(['few', 'many', 'some'])

  expect(direction().getBoundingClientRect().right).toBeLessThanOrEqual(390)
  expect(document.documentElement.scrollWidth).toBe(390)
  const frame = document.querySelector('.table-scroll')!
  expect(frame.scrollWidth).toBe(frame.clientWidth)
})
