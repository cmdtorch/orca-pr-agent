import type { Key, ReactNode } from 'react'
import { SelectField } from './fields'
import type { Direction, Sorting } from './filters'

export interface Column<Row> {
  /** Empty: the column has buttons. */
  title: string
  /** at the right edge, with digits of one width */
  number?: boolean
  /** The name to sort by. Without it the title cannot be pressed. */
  sort?: string
  /** The direction of the first press: "desc" for a `number`, "asc" for others. A time needs "desc" for the newest. */
  first?: Direction
  cell: (row: Row) => ReactNode
}

interface TableProps<Row> {
  /** the name of the table for a screen reader */
  label: string
  columns: Column<Row>[]
  rows: readonly Row[]
  rowKey: (row: Row) => Key
  /** The order of the rows, from `useFilters` or `useLocalList`. The table only shows it and does not sort. */
  sorting?: Sorting
  /** A row that stays the last one in every order and on every page. */
  sum?: Row
}

const TURNED: Record<Direction, Direction> = { asc: 'desc', desc: 'asc' }
const WORDS = { asc: 'ascending', desc: 'descending' } as const

/** A table that stands in a `<Card flush>`. On a phone each row is a block with the name of each value, and the field
 *  "Sort by" stands in the place of the titles. The roles are written out, because this layout takes them from the
 *  elements. */
export function Table<Row>({ label, columns, rows, rowKey, sorting, sum }: TableProps<Row>) {
  const cells = (row: Row) => columns.map(({ title, number, cell }, index) => (
    <td key={index} role="cell" className={number ? 'number' : undefined} data-label={title || undefined}>
      <div className={title ? undefined : 'actions'}>{cell(row)}</div>
    </td>
  ))
  return (
    <div className="table-scroll">
      {sorting && <SortBar columns={columns} sorting={sorting} />}
      <table role="table" aria-label={label}>
        <thead role="rowgroup">
          <tr role="row">
            {columns.map((column, index) => <Title key={index} column={column} sorting={sorting} />)}
          </tr>
        </thead>
        <tbody role="rowgroup">
          {rows.map((row) => <tr role="row" key={rowKey(row)}>{cells(row)}</tr>)}
          {sum !== undefined && <tr role="row">{cells(sum)}</tr>}
        </tbody>
      </table>
    </div>
  )
}

/** The first press sorts by the column, and the next one turns the direction. */
function Title<Row>({ column, sorting }: { column: Column<Row>; sorting: Sorting | undefined }) {
  const { title, number, sort } = column
  const className = number ? 'number' : undefined
  if (!sorting || sort === undefined) {
    return <th role="columnheader" className={className} aria-label={title ? undefined : 'Actions'}>{title}</th>
  }
  const { order, onSort } = sorting
  const isUsed = order.sort === sort
  // The title has its name also on a phone, where the button is hidden.
  return (
    <th role="columnheader" className={className} aria-label={title} aria-sort={isUsed ? WORDS[order.direction] : undefined}>
      <button type="button" className="sort-button"
        onClick={() => onSort({ sort, direction: isUsed ? TURNED[order.direction] : firstDirection(column) })}>
        {title}
      </button>
    </th>
  )
}

/** The sorting on a phone. */
function SortBar<Row>({ columns, sorting: { order, onSort } }: { columns: Column<Row>[]; sorting: Sorting }) {
  const sortable = columns.filter(({ sort }) => sort !== undefined)
  if (sortable.length === 0) return null
  const direction = `Direction: ${WORDS[order.direction]}`
  return (
    <div className="sort-bar">
      <SelectField label="Sort by" value={order.sort} options={sortable.map(({ sort, title }) => ({ value: sort!, text: title }))}
        onChange={(sort) => onSort({ sort, direction: firstDirection(sortable.find((column) => column.sort === sort)!) })} />
      <button type="button" className="button sort-direction" aria-label={direction} title={direction}
        onClick={() => onSort({ ...order, direction: TURNED[order.direction] })}>
        {order.direction === 'asc' ? '↑' : '↓'}
      </button>
    </div>
  )
}

const firstDirection = <Row,>({ first, number }: Column<Row>): Direction => first ?? (number ? 'desc' : 'asc')
