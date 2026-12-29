/** Times, durations and numbers as text. All times are in UTC, whatever the device uses. `now` is in milliseconds and
 *  comes from `useNow()`. A time is a text of the server. null shows as "—". */

const SECOND = 1000
const DAY = 24 * 3600 * SECOND
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
const WEEKDAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat']
export const NONE = '—'

const two = (number: number) => String(number).padStart(2, '0')
const clock = (date: Date) => `${two(date.getUTCHours())}:${two(date.getUTCMinutes())}`
const clockWithSeconds = (date: Date) => `${clock(date)}:${two(date.getUTCSeconds())}`
const dayAndMonth = (date: Date) => `${date.getUTCDate()} ${MONTHS[date.getUTCMonth()]}`

/** Days from `now` until the time: 0 is today, -1 yesterday. */
const daysFrom = (now: number, date: Date) => Math.floor(date.getTime() / DAY) - Math.floor(now / DAY)

/** "26 Dec", or "26 Dec 2025" in another year. */
function dayInYear(date: Date, now: number): string {
  const year = date.getUTCFullYear()
  return year === new Date(now).getUTCFullYear() ? dayAndMonth(date) : `${dayAndMonth(date)} ${year}`
}

/** "Today, 11:57", "Yesterday, 18:22", "26 Dec, 09:14", "26 Dec 2025, 09:14" */
export function formatTime(at: string, now: number): string {
  const date = new Date(at)
  const days = daysFrom(now, date)
  return `${days === 0 ? 'Today' : days === -1 ? 'Yesterday' : dayInYear(date, now)}, ${clock(date)}`
}

/** "29 Dec, 12:02:11": for the log and the attempts */
export function formatSeconds(at: string, now: number): string {
  const date = new Date(at)
  return `${dayInYear(date, now)}, ${clockWithSeconds(date)}`
}

/** The times of the steps of one attempt: "10:48:10", or with the day when the attempt went over midnight. */
export function formatSteps(times: string[], now: number): string[] {
  const inOneDay = new Set(times.map((at) => Math.floor(Date.parse(at) / DAY))).size <= 1
  return times.map((at) => (inOneDay ? clockWithSeconds(new Date(at)) : formatSeconds(at, now)))
}

/** "11:57" */
export const formatClock = (at: string | number) => clock(new Date(at))

/** "19 Nov" */
export const formatDay = (at: string) => dayAndMonth(new Date(at))

/** "Wed 23" */
export function formatWeekday(at: string): string {
  const date = new Date(at)
  return `${WEEKDAYS[date.getUTCDay()]} ${date.getUTCDate()}`
}

/** "today at 14:00", "tomorrow at 02:00", "yesterday at 14:00", "Thu 31 Dec at 09:00" */
export function formatReset(at: string, now: number): string {
  const date = new Date(at)
  const word = { [-1]: 'yesterday', 0: 'today', 1: 'tomorrow' }[daysFrom(now, date)]
  return `${word ?? `${WEEKDAYS[date.getUTCDay()]} ${dayAndMonth(date)}`} at ${clock(date)}`
}

/** "30 s", "2 min", "1 h", "3 days": only the biggest unit */
export function formatAge(seconds: number): string {
  const whole = Math.max(0, Math.floor(seconds))
  if (whole < 60) return `${whole} s`
  if (whole < 3600) return `${Math.floor(whole / 60)} min`
  if (whole < 86400) return `${Math.floor(whole / 3600)} h`
  return plural(Math.floor(whole / 86400), 'day')
}

/** "2 min ago" */
export const formatAgo = (at: string, now: number) => `${formatAge((now - Date.parse(at)) / SECOND)} ago`

/** "40 s", "6 min 05 s", "5 h 20 min", "2 days 3 h": two units, without one that is 0 */
export function formatDuration(seconds: number | null): string {
  if (seconds === null) return NONE
  const whole = Math.max(0, Math.round(seconds))
  const units: [number, string][] = [
    [Math.floor(whole / 86400), Math.floor(whole / 86400) === 1 ? 'day' : 'days'],
    [Math.floor(whole / 3600) % 24, 'h'],
    [Math.floor(whole / 60) % 60, 'min'],
    [whole % 60, 's'],
  ]
  const first = units.findIndex(([number]) => number > 0)
  if (first < 0) return '0 s'
  return units.slice(first, first + 2).filter(([number]) => number > 0)
    .map(([number, unit], index) => `${index > 0 && unit === 's' ? String(number).padStart(2, '0') : number} ${unit}`).join(' ')
}

/** "950", "212K", "18.4M" */
export function formatTokens(tokens: number | null): string {
  if (tokens === null) return NONE
  const whole = Math.round(tokens)
  if (whole < 1000) return String(whole)
  const thousands = Math.round(whole / 1000)
  return thousands < 1000 ? `${thousands}K` : `${(whole / 1_000_000).toFixed(1)}M`
}

/** "38%" */
export const formatPercent = (percent: number | null) => (percent === null ? NONE : `${Math.round(percent)}%`)

/** "1 review", "4 reviews" */
export const plural = (count: number, one: string, many = `${one}s`) => `${count} ${count === 1 ? one : many}`

/** "not ready" to "Not ready" */
export const capitalize = (text: string) => text.charAt(0).toUpperCase() + text.slice(1)
