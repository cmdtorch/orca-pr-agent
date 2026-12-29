import { beforeAll, expect, test } from 'vitest'
import {
  formatAge, formatAgo, formatClock, formatDay, formatDuration, formatPercent, formatReset, formatSeconds, formatSteps,
  formatTime, formatTokens, formatWeekday, plural,
} from './format'

const at = (time: string) => Date.parse(time)
const NOW = at('2026-12-29T12:04:00Z')

// `vitest.config.ts` sets the time zone of all tests in jsdom: UTC+4.
beforeAll(() => expect(new Date().getTimezoneOffset()).toBe(-240))

// @scenario web-app :: Days of a time
test('a time shows its day in words', () => {
  expect(formatTime('2026-12-29T11:57:59Z', NOW)).toBe('Today, 11:57')
  expect(formatTime('2026-12-28T18:22:00Z', NOW)).toBe('Yesterday, 18:22')
  expect(formatTime('2026-12-26T09:14:00Z', NOW)).toBe('26 Dec, 09:14')
  expect(formatTime('2025-12-26T09:14:00Z', NOW)).toBe('26 Dec 2025, 09:14')
})

test('a day ends at midnight UTC, also between two years', () => {
  expect(formatTime('2026-12-29T00:00:00Z', NOW)).toBe('Today, 00:00')
  expect(formatTime('2026-12-28T23:59:59Z', NOW)).toBe('Yesterday, 23:59')
  expect(formatTime('2026-12-27T23:59:59Z', NOW)).toBe('27 Dec, 23:59')
  expect(formatTime('2026-12-31T18:22:00Z', at('2027-01-01T00:30:00Z'))).toBe('Yesterday, 18:22')
})

// @scenario web-app :: Times with seconds
test('the log and the attempts show seconds', () => {
  expect(formatSeconds('2026-12-29T12:02:11Z', NOW)).toBe('29 Dec, 12:02:11')
  expect(formatSeconds('2025-12-29T12:02:11Z', NOW)).toBe('29 Dec 2025, 12:02:11')
  expect(formatSteps(['2026-12-29T10:48:10Z', '2026-12-29T10:59:15.123456Z'], NOW)).toEqual(['10:48:10', '10:59:15'])
  expect(formatSteps(['2026-12-28T23:58:10Z', '2026-12-29T00:04:15Z'], NOW))
    .toEqual(['28 Dec, 23:58:10', '29 Dec, 00:04:15'])
})

// @scenario web-app :: Time ago
test('the queue shows how long ago a review came in', () => {
  const before = (seconds: number) => formatAgo(new Date(NOW - seconds * 1000).toISOString(), NOW)
  expect(before(30)).toBe('30 s ago')
  expect(before(2 * 60)).toBe('2 min ago')
  expect(before(3600)).toBe('1 h ago')
  expect(before(3 * 86400)).toBe('3 days ago')
  expect([before(0), before(-5), before(59), before(60), before(3599), before(86399), before(86400)])
    .toEqual(['0 s ago', '0 s ago', '59 s ago', '1 min ago', '59 min ago', '23 h ago', '1 day ago'])
})

// @scenario web-app :: Time of a reset
test('a reset shows its day', () => {
  const now = at('2026-12-29T22:00:00Z')
  expect(formatReset('2026-12-29T23:00:00Z', now)).toBe('today at 23:00')
  expect(formatReset('2026-12-30T02:00:00Z', now)).toBe('tomorrow at 02:00')
  expect(formatReset('2026-12-31T09:00:00Z', now)).toBe('Thu 31 Dec at 09:00')
  expect(formatReset('2026-12-29T14:00:00Z', now)).toBe('today at 14:00')
  expect(formatReset('2026-12-28T14:00:00Z', now)).toBe('yesterday at 14:00')
  expect(formatReset('2026-12-24T09:00:00Z', now)).toBe('Thu 24 Dec at 09:00')
})

// @scenario web-app :: Device in another time zone
test('the time zone of the device changes nothing', () => {
  expect(new Date('2026-12-29T11:57:00Z').getHours()).toBe(15)
  expect(formatTime('2026-12-29T11:57:00Z', NOW)).toBe('Today, 11:57')
  expect(formatClock('2026-12-29T11:57:00Z')).toBe('11:57')
  expect(formatTime('2026-12-29T21:30:00Z', at('2026-12-29T21:40:00Z'))).toBe('Today, 21:30') // the 30th in UTC+4
})

// @scenario review-tokens :: Form of the numbers
test('tokens show with K and M', () => {
  expect([950, 212_400, 999_700, 18_430_000].map(formatTokens)).toEqual(['950', '212K', '1.0M', '18.4M'])
  expect([0, 999, 1000, 999_499, 999_500, 999.6].map(formatTokens)).toEqual(['0', '999', '1K', '999K', '1.0M', '1K'])
  expect(formatTokens(null)).toBe('—')
})

test('other numbers and days', () => {
  expect([36 / 0.96, 0, 100, null].map(formatPercent)).toEqual(['38%', '0%', '100%', '—'])
  expect([0, 40, 365, 400, 420, 19_200, 7200, 183_600, null].map(formatDuration))
    .toEqual(['0 s', '40 s', '6 min 05 s', '6 min 40 s', '7 min', '5 h 20 min', '2 h', '2 days 3 h', '—'])
  expect([60, 3 * 3600, 12 * 86400].map(formatAge)).toEqual(['1 min', '3 h', '12 days'])
  expect([formatDay('2026-11-19T09:00:00Z'), formatWeekday('2026-12-23')]).toEqual(['19 Nov', 'Wed 23'])
  expect([plural(0, 'review'), plural(1, 'review'), plural(1200, 'entry', 'entries')])
    .toEqual(['0 reviews', '1 review', '1200 entries'])
})
