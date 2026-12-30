/** The search, the sorting and the pages of a list, with a list of its own for each of the three kinds. */
import { act, fireEvent, screen, within } from '@testing-library/react'
import { useState } from 'react'
import { useLocation, useNavigate } from 'react-router'
import { beforeEach, expect, test } from 'vitest'
import { passTime, setClock, show } from '../test/render'
import { SearchField, SelectField } from './fields'
import { useExistingPage, useFilters } from './filters'
import { useLocalList } from './local-list'
import { Pager } from './pager'
import { Table, type Column } from './table'

interface Entry {
  name: string
  author: string
  repository: string
  tokens: number | null
  /** in seconds */
  age: number
}

const entry = (name: string, values: Partial<Entry> = {}): Entry =>
  ({ name, author: 'anna', repository: 'acme/a', tokens: 1, age: 1, ...values })

/** "entry 1", "entry 2", ... The one with the number 1 is the oldest. */
const entries = (count: number, values: Partial<Entry> = {}) =>
  Array.from({ length: count }, (_, index) => entry(`entry ${index + 1}`, { age: 1000 - index, ...values }))

const COLUMNS: Column<Entry>[] = [
  { title: 'Name', cell: ({ name }) => name },
  { title: 'Author', sort: 'author', cell: ({ author }) => author },
  { title: 'Tokens', sort: 'tokens', number: true, cell: ({ tokens }) => tokens ?? '—' },
  { title: 'Age', sort: 'age', first: 'desc', cell: ({ age }) => age },
]
const SORTS = {
  author: ({ author }: Entry) => author,
  tokens: ({ tokens }: Entry) => tokens,
  age: ({ age }: Entry) => age,
}

/** A whole list with its view in the address. */
function AddressList({ rows }: { rows: Entry[] | undefined }) {
  const filters = useFilters(['search', 'repository'],
    { sorts: ['author', 'tokens', 'age'], first: { sort: 'age', direction: 'desc' } })
  const { values, set } = filters
  const list = useLocalList({
    rows, filters, sorts: SORTS,
    searched: ({ name }) => name,
    matches: ({ repository }) => !values.repository || repository === values.repository,
  })
  const navigate = useNavigate()
  return (
    <>
      <SearchField {...filters.search} placeholder="Title or number" />
      <SelectField label="Repository" all="All repositories" options={['acme/a', 'acme/b']} value={values.repository}
        onChange={(repository) => set({ repository })} />
      <button onClick={filters.clear}>Clear filters</button>
      <button onClick={() => void navigate(-1)}>Back</button>
      <p>Total {list.total}</p>
      <Table label="Entries" columns={COLUMNS} rows={list.rows} rowKey={({ name }) => name} sorting={list.sorting} />
      <Pager {...list.pager} />
      <i data-testid="address">{useLocation().search}</i>
      <output>{JSON.stringify(filters.asked)}</output>
    </>
  )
}

/** A whole list with its view in the page. */
function PageList({ label, rows, sum, resetOn }: { label: string; rows: Entry[]; sum?: Entry; resetOn?: string }) {
  const list = useLocalList({ rows, sorts: SORTS, first: { sort: 'tokens', direction: 'desc' }, resetOn })
  return (
    <section aria-label={label}>
      <Table label={label} columns={COLUMNS} rows={list.rows} rowKey={({ name }) => name} sorting={list.sorting} sum={sum} />
      <Pager {...list.pager} />
    </section>
  )
}

const address = () => screen.getByTestId('address').textContent
const asked = () => JSON.parse(screen.getByRole('status').textContent) as Record<string, unknown>
const table = (name = 'Entries') => within(screen.getByRole('table', { name }))
const names = (label?: string) =>
  table(label).getAllByRole('row').slice(1).map((row) => within(row).getAllByRole('cell')[0]!.textContent)
const title = (name: string, label?: string) => table(label).getByRole('columnheader', { name })
const titleButton = (name: string, label?: string) => within(title(name, label)).getByRole('button', { name })
const search = () => screen.getByRole('searchbox', { name: 'Search' })
const next = () => screen.getByRole('button', { name: 'Next' })

beforeEach(() => setClock())

// @scenario list-controls :: Search and filter together
test('the list holds only what matches the search and the filter', async () => {
  const { user } = show(<AddressList rows={[
    entry('Round tax', { repository: 'acme/a' }),
    entry('round TAX again', { repository: 'acme/b' }),
    entry('Other', { repository: 'acme/b' }),
  ]} />)
  await user.selectOptions(screen.getByLabelText('Repository'), 'acme/b')
  await user.type(search(), ' Tax ')
  await passTime(0.3)
  expect(names()).toEqual(['round TAX again'])
  expect(screen.getByText('Total 1')).toBeVisible()
  expect(address()).toBe('?repository=acme%2Fb&search=Tax')
  expect(search()).toHaveValue(' Tax ')
})

// @scenario list-controls :: Only spaces
test('a search with only spaces shows the same entries as an empty one', async () => {
  const { user } = show(<AddressList rows={entries(60)} />, '/?page=2')
  const before = names()
  expect(before).toHaveLength(10)
  await user.type(search(), '   ')
  await passTime(1)
  expect(names()).toEqual(before)
  expect(address()).toBe('?page=2')
  expect(asked().search).toBe('')
})

test('spaces in the address are no search', () => {
  show(<AddressList rows={entries(2)} />, '/?search=%20%20')
  expect(names()).toHaveLength(2)
  expect(asked().search).toBe('')
})

test('the search waits 300 ms after the last key', async () => {
  show(<AddressList rows={entries(3)} />)
  fireEvent.change(search(), { target: { value: 'entry' } })
  await passTime(0.2)
  fireEvent.change(search(), { target: { value: 'entry 2' } })
  await passTime(0.2)
  expect(address()).toBe('')
  await passTime(0.15)
  expect(address()).toBe('?search=entry+2')
  expect(names()).toEqual(['entry 2'])
})

test('a search that waits keeps a filter that changes meanwhile', async () => {
  show(<AddressList rows={[...entries(2), entry('entry b', { repository: 'acme/b' })]} />)
  fireEvent.change(search(), { target: { value: 'entry' } })
  await passTime(0.1)
  fireEvent.change(screen.getByLabelText('Repository'), { target: { value: 'acme/b' } })
  expect(search()).toHaveValue('entry')
  await passTime(0.3)
  expect(address()).toBe('?repository=acme%2Fb&search=entry')
  expect(names()).toEqual(['entry b'])
})

test('two changes in one moment are both kept', () => {
  show(<AddressList rows={entries(2)} />)
  act(() => {
    screen.getByLabelText<HTMLSelectElement>('Repository').value = 'acme/a'
    screen.getByLabelText('Repository').dispatchEvent(new Event('change', { bubbles: true }))
    titleButton('Tokens').click()
  })
  expect(address()).toBe('?repository=acme%2Fa&sort=tokens&direction=desc')
})

test('"Clear filters" also stops a search that waits, and keeps the sorting', async () => {
  show(<AddressList rows={entries(3)} />, '/?repository=acme%2Fb&sort=tokens&direction=asc&page=2')
  fireEvent.change(search(), { target: { value: 'entry 2' } })
  fireEvent.click(screen.getByRole('button', { name: 'Clear filters' }))
  expect(search()).toHaveValue('')
  await passTime(1)
  expect(address()).toBe('?sort=tokens&direction=asc')
  expect(names()).toHaveLength(3)
  expect(title('Tokens')).toHaveAttribute('aria-sort', 'ascending')
})

test('"Clear filters" empties a search that is in the address', async () => {
  show(<AddressList rows={entries(3)} />, '/?search=nothing')
  expect(search()).toHaveValue('nothing')
  expect(names()).toEqual([])
  fireEvent.click(screen.getByRole('button', { name: 'Clear filters' }))
  await passTime(1)
  expect(search()).toHaveValue('')
  expect(names()).toHaveLength(3)
})

test('the search field follows the address back', async () => {
  const { user } = show(<AddressList rows={entries(60)} />, '/?search=entry')
  await user.click(next())
  await user.clear(search())
  await user.type(search(), '7')
  await passTime(0.3)
  expect(address()).toBe('?search=7')
  await user.click(screen.getByRole('button', { name: 'Back' }))
  expect(address()).toBe('?search=entry')
  expect(search()).toHaveValue('entry')
})

// @scenario list-controls :: Sort by a text
test('texts are sorted from A to Z in any letter case', async () => {
  const { user } = show(<AddressList rows={['maria', 'Alex', 'boris'].map((author) => entry(author, { author }))} />)
  await user.click(titleButton('Author'))
  expect(names()).toEqual(['Alex', 'boris', 'maria'])
  expect(title('Author')).toHaveAttribute('aria-sort', 'ascending')
  await user.click(titleButton('Author'))
  expect(names()).toEqual(['maria', 'boris', 'Alex'])
  expect(title('Author')).toHaveAttribute('aria-sort', 'descending')
})

test('the first order shows, and each column begins with its own direction', async () => {
  const { user } = show(<AddressList rows={[entry('new', { age: 1 }), entry('old', { age: 9 })]} />)
  expect(names()).toEqual(['old', 'new'])
  expect(title('Age')).toHaveAttribute('aria-sort', 'descending')
  expect(title('Author')).not.toHaveAttribute('aria-sort')
  expect(within(title('Name')).queryByRole('button')).not.toBeInTheDocument()
  await user.click(titleButton('Age'))
  expect(names()).toEqual(['new', 'old'])
  await user.click(titleButton('Author'))
  await user.click(titleButton('Age'))
  expect(names()).toEqual(['old', 'new'])
  expect(address()).toBe('')
})

test('an entry without a value is the last one in both directions', async () => {
  const { user } = show(<AddressList rows={[
    entry('unknown', { tokens: null }), entry('few', { tokens: 0 }), entry('many', { tokens: 10 }), entry('some', { tokens: 9 }),
  ]} />)
  await user.click(titleButton('Tokens'))
  expect(names()).toEqual(['many', 'some', 'few', 'unknown'])
  await user.click(titleButton('Tokens'))
  expect(names()).toEqual(['few', 'some', 'many', 'unknown'])
})

test('a column can be sorted by a text and then by a number', () => {
  const rows = ['acme/b 2', 'acme/a 10', 'Acme/a 9'].map((name) => entry(name))
  function Names() {
    const list = useLocalList({
      rows, first: { sort: 'name', direction: 'asc' },
      sorts: { name: ({ name }) => [name.split(' ')[0]!, Number(name.split(' ')[1])] },
    })
    return <output>{list.rows.map(({ name }) => name).join()}</output>
  }
  show(<Names />)
  expect(screen.getByRole('status')).toHaveTextContent('Acme/a 9,acme/a 10,acme/b 2')
})

// @scenario list-controls :: List with one page
test('a list with 50 entries has no buttons for pages', () => {
  const { rerender } = show(<AddressList rows={entries(50)} />)
  expect(names()).toHaveLength(50)
  expect(screen.queryByRole('button', { name: 'Previous' })).not.toBeInTheDocument()
  expect(screen.queryByRole('button', { name: 'Next' })).not.toBeInTheDocument()
  expect(screen.queryByText(/of 50/)).not.toBeInTheDocument()
  rerender(<AddressList rows={entries(51)} />)
  expect(names()).toHaveLength(50)
  expect(screen.getByText('1–50 of 51')).toBeVisible()
  expect(next()).toBeEnabled()
})

// @scenario list-controls :: Change of the list opens page 1
test.each([
  ['the search', () => fireEvent.change(search(), { target: { value: 'entry' } })],
  ['a filter', () => fireEvent.change(screen.getByLabelText('Repository'), { target: { value: 'acme/a' } })],
  ['the column', () => fireEvent.click(titleButton('Tokens'))],
  ['the direction', () => fireEvent.click(titleButton('Age'))],
])('a change of %s opens page 1', async (_, change) => {
  const { user } = show(<AddressList rows={entries(60)} />)
  await user.click(next())
  expect(screen.getByText('51–60 of 60')).toBeVisible()
  expect(asked().page).toBe(2)
  change()
  await passTime(0.3)
  expect(screen.getByText('1–50 of 60')).toBeVisible()
  expect(names()).toHaveLength(50)
  expect(asked().page).toBe(1)
})

// @scenario list-controls :: Page exists no more
test('page 1 shows when the last entry of page 2 leaves the list', async () => {
  const { user, rerender } = show(<AddressList rows={entries(51)} />)
  await user.click(next())
  expect(names()).toEqual(['entry 51'])
  rerender(<AddressList rows={entries(50)} />)
  expect(names()).toHaveLength(50)
  expect(names()[0]).toBe('entry 1')
  expect(address()).toBe('')
  rerender(<AddressList rows={entries(51)} />)
  expect(screen.getByText('1–50 of 51')).toBeVisible()
})

test('page 2 in the address stays while the list loads', () => {
  const { rerender } = show(<AddressList rows={undefined} />, '/?page=2')
  expect(address()).toBe('?page=2')
  rerender(<AddressList rows={entries(51)} />)
  expect(names()).toEqual(['entry 51'])
})

test('a list of the server asks for page 1 when its page exists no more', () => {
  const Paged = ({ total, isOld }: { total: number; isOld: boolean }) => {
    const filters = useFilters(['search'], { sorts: ['tokens', 'age'], first: { sort: 'age', direction: 'desc' } })
    useExistingPage(filters, { data: { total }, isPlaceholderData: isOld }, 50)
    return <output>{JSON.stringify(filters.asked)}</output>
  }
  const { rerender } = show(<Paged total={51} isOld={false} />, '/?page=2&sort=tokens&direction=asc')
  expect(asked()).toEqual({ search: '', sort: 'tokens', direction: 'asc', page: 2 })
  rerender(<Paged total={3} isOld />) // the number of the list before, while page 2 loads
  expect(asked().page).toBe(2)
  rerender(<Paged total={50} isOld={false} />)
  expect(asked()).toEqual({ search: '', sort: 'tokens', direction: 'asc', page: 1 })
})

// @scenario list-controls :: Unknown sorting in the address
test.each([
  '?sort=price&direction=asc', '?sort=constructor&direction=asc', '?sort=tokens&direction=up', '?sort=tokens', '?direction=asc',
])('the address %s shows the first order', (unknown) => {
  show(<AddressList rows={[entry('new', { age: 1, tokens: 1 }), entry('old', { age: 9, tokens: 5 }), entry('mid', { age: 5, tokens: 9 })]} />,
    `/${unknown}`)
  expect(names()).toEqual(['old', 'mid', 'new'])
  expect(title('Age')).toHaveAttribute('aria-sort', 'descending')
  expect(title('Tokens')).not.toHaveAttribute('aria-sort')
  expect(asked()).toMatchObject({ sort: 'age', direction: 'desc' })
})

test('two lists of a page have their own order and pages', async () => {
  const rows = entries(55).map((row, index) => ({ ...row, tokens: index }))
  const { user } = show(<><PageList label="Authors" rows={rows} /><PageList label="Repositories" rows={rows} /></>)
  const authors = within(screen.getByRole('region', { name: 'Authors' }))
  const repositories = within(screen.getByRole('region', { name: 'Repositories' }))
  await user.click(authors.getByRole('button', { name: 'Next' }))
  expect(authors.getByText('51–55 of 55')).toBeVisible()
  expect(repositories.getByText('1–50 of 55')).toBeVisible()
  await user.click(titleButton('Tokens', 'Authors'))
  expect(authors.getByText('1–50 of 55')).toBeVisible()
  expect(names('Authors')[0]).toBe('entry 1')
  expect(names('Repositories')[0]).toBe('entry 55')
})

test('a filter of the page opens page 1 and keeps the order', async () => {
  function Filtered() {
    const [days, setDays] = useState('7')
    return (
      <>
        <button onClick={() => setDays(days === '7' ? '30' : '7')}>Period</button>
        <PageList label="Authors" rows={entries(55)} resetOn={days} />
      </>
    )
  }
  const { user } = show(<Filtered />)
  await user.click(titleButton('Tokens', 'Authors'))
  await user.click(next())
  await user.click(screen.getByRole('button', { name: 'Period' }))
  expect(screen.getByText('1–50 of 55')).toBeVisible()
  expect(title('Tokens', 'Authors')).toHaveAttribute('aria-sort', 'ascending')
  await user.click(screen.getByRole('button', { name: 'Period' }))
  expect(screen.getByText('1–50 of 55')).toBeVisible()
})

test('the row with the sum is the last one on each page and does not count', async () => {
  const { user } = show(<PageList label="Tokens" rows={entries(60)} sum={entry('All', { tokens: 60 })} />)
  expect(names('Tokens')).toHaveLength(51)
  expect(names('Tokens').at(-1)).toBe('All')
  await user.click(titleButton('Tokens', 'Tokens'))
  expect(names('Tokens').at(-1)).toBe('All')
  await user.click(next())
  expect(names('Tokens')).toHaveLength(11)
  expect(names('Tokens').at(-1)).toBe('All')
  expect(screen.getByText('51–60 of 60')).toBeVisible()
})
