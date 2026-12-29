/** Bars and charts out of HTML and CSS. The numbers are texts, so a screen reader reads them. */
import { useLayoutEffect, useRef, type CSSProperties } from 'react'
import './chart.css'

/** A horizontal bar. `percent` is the filled part. The number stands as a text next to it. */
export function Bar({ percent, color, height, isFull }:
  { percent: number; color?: string; height?: number; isFull?: boolean }) {
  return (
    <div className="bar" style={{ height }} aria-hidden="true">
      <div className={isFull ? 'bar-full' : undefined} style={{ width: `${percent}%`, background: color }} />
    </div>
  )
}

export interface Column {
  key: string
  /** stands below the bar */
  label: string
  value: number
  /** stands above the bar */
  text: string
  /** the present day or week */
  isNow?: boolean
  /** in the colour of a warning */
  isFull?: boolean
}

interface ChartProps {
  /** the name of the chart for a screen reader */
  label: string
  /** the oldest first */
  columns: Column[]
  /** the value of the highest bar, and its height in pixels */
  highest: number
  height: number
  /** how many columns are in sight; the earlier ones come with a scroll inside of the chart */
  inSight?: number
  /** All columns stand side by side and get narrow. Only some of them show their label. */
  dense?: boolean
}

/** From this number of columns on: the columns from one label to the next, the least width of a column in pixels, the
 *  part of it that the bar takes, and whether there is place for the numbers. */
const DENSITIES = [
  { from: 101, step: 30, width: 1.5, bar: '100%', hasNumbers: false },
  { from: 32, step: 14, width: 3.5, bar: '80%', hasNumbers: false },
  { from: 0, step: 7, width: 19, bar: '80%', hasNumbers: true },
]

/** Vertical bars. It opens at the last column. */
export function ColumnChart({ label, columns, highest, height, inSight = columns.length, dense }: ChartProps) {
  const chart = useRef<HTMLOListElement>(null)
  const count = columns.length
  useLayoutEffect(() => { chart.current!.scrollLeft = chart.current!.scrollWidth }, [count])

  const density = dense ? DENSITIES.find(({ from }) => count >= from)! : undefined
  const hasLabel = (index: number) =>
    !density || ((count - 1 - index) % density.step === 0 && index >= density.step / 2)
  const hasNumbers = !density || density.hasNumbers
  const sizes = {
    '--in-sight': Math.min(count, inSight),
    ...(density && { '--narrowest': `${density.width}px`, '--bar': density.bar }),
  } as CSSProperties
  return (
    <ol role="list" aria-label={label} ref={chart} className={`chart ${dense ? 'chart-dense' : ''}`} style={sizes}
      tabIndex={dense || count > inSight ? 0 : undefined}>
      {columns.map((column, index) => (
        <li key={column.key} title={hasNumbers ? undefined : `${column.label}: ${column.text}`}
          className={`chart-column ${column.isNow ? 'chart-now' : ''} ${column.isFull ? 'chart-full' : ''}`}>
          <span className={hasLabel(index) ? 'chart-label' : 'chart-hidden'}>{column.label}</span>
          <span className={hasNumbers ? 'mono' : 'chart-hidden'}>{column.text}</span>
          <i style={{ height: column.value && Math.max(2, height * column.value / highest) }} />
        </li>
      ))}
    </ol>
  )
}
