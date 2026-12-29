import type { Hold, LimitWindow } from '../api/types'
import { formatReset, plural } from './format'
import { Notice } from './section'

const NAMES = { five_hour: '5-hour', week: 'weekly' }

/** Whether a used-up limit holds the queue now. After the reset time the last answer of the server can still have it. */
export const isHeld = (hold: Hold | null, now: number): hold is Hold =>
  hold !== null && (hold.until === null || Date.parse(hold.until) > now)

/** What is used of a window now. The server keeps the last report, so after the reset time it is 0. */
export function usedNow({ used_percent, resets_at }: LimitWindow, now: number): { percent: number; wasReset: boolean } {
  const wasReset = resets_at !== null && Date.parse(resets_at) <= now
  return { percent: wasReset ? 0 : used_percent, wasReset }
}

/** Says which limit is used up, how many reviews wait and when the queue goes on. Without a used-up limit it shows
 *  nothing. `hold` and `waiting` are in the answer of `statusQuery`. */
export function LimitNotice({ hold, waiting, now }: { hold: Hold | null; waiting: number; now: number }) {
  if (!isHeld(hold, now)) return null
  const names = hold.limits.flatMap((limit) => (limit === 'other' ? [] : [NAMES[limit]]))
  const which = names.length === 0 ? 'A limit of the subscription is'
    : names.length === 1 ? `The ${names[0]} limit of the subscription is`
      : `The ${names.join(' and the ')} limit of the subscription are`
  const wait = waiting === 0 ? 'No review waits' : `${plural(waiting, 'review')} ${waiting === 1 ? 'waits' : 'wait'}`
  return (
    <Notice icon="subscription">
      <b>{which} used up.</b> {wait}. The queue goes on by itself {whenItGoesOn(hold.until, now)}.
    </Notice>
  )
}

function whenItGoesOn(until: string | null, now: number): string {
  if (until === null) return 'when the limit resets'
  const reset = formatReset(until, now)
  return /^(today|tomorrow)/.test(reset) ? reset : `on ${reset}`
}
