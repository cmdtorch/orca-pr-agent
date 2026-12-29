import type { Key, ReactNode } from 'react'

export interface Column<Row> {
  /** Empty: the column has buttons. */
  title: string
  /** at the right edge, with digits of one width */
  number?: boolean
  cell: (row: Row) => ReactNode
}

interface TableProps<Row> {
  /** the name of the table for a screen reader */
  label: string
  columns: Column<Row>[]
  rows: Row[]
  rowKey: (row: Row) => Key
}

/** A table that stands in a `<Card flush>`. On a phone each row is a block with the name of each value. The roles are
 *  written out, because this layout takes them from the elements. */
export function Table<Row>({ label, columns, rows, rowKey }: TableProps<Row>) {
  return (
    <div className="table-scroll">
      <table role="table" aria-label={label}>
        <thead role="rowgroup">
          <tr role="row">
            {columns.map(({ title, number }, index) => (
              <th key={index} role="columnheader" className={number ? 'number' : undefined}
                aria-label={title ? undefined : 'Actions'}>{title}</th>
            ))}
          </tr>
        </thead>
        <tbody role="rowgroup">
          {rows.map((row) => (
            <tr role="row" key={rowKey(row)}>
              {columns.map(({ title, number, cell }, index) => (
                <td key={index} role="cell" className={number ? 'number' : undefined} data-label={title || undefined}>
                  <div className={title ? undefined : 'actions'}>{cell(row)}</div>
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
