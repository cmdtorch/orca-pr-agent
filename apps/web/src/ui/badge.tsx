import type { ReactNode } from 'react'
import type { ReviewState, Verdict } from '../api/types'
import { capitalize, NONE } from './format'

export type Tone = 'neutral' | 'ok' | 'warning' | 'bad' | 'info'

export function Badge({ tone = 'neutral', children }: { tone?: Tone; children: ReactNode }) {
  return <span className={`badge badge-${tone}`}>{children}</span>
}

const STATES: Record<ReviewState, Tone> = {
  waiting: 'neutral', running: 'info', done: 'ok', failed: 'bad', cancelled: 'neutral',
}

/** "Waiting", "Running", "Done", "Failed" or "Cancelled" */
export const StateBadge = ({ state }: { state: ReviewState }) => <Badge tone={STATES[state]}>{capitalize(state)}</Badge>

/** "Ready" or "Not ready"; "—" without a verdict */
export const VerdictBadge = ({ verdict }: { verdict: Verdict | null }) =>
  verdict ? <Badge tone={verdict === 'ready' ? 'ok' : 'warning'}>{capitalize(verdict)}</Badge> : NONE
