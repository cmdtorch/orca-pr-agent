/** Short names for the answers of the server. `schema.ts` is generated from its routes. */
import type { components, paths } from './schema'

type Schemas = components['schemas']
type ReviewQuery = NonNullable<paths['/api/v1/reviews']['get']['parameters']['query']>

export type Session = Schemas['SessionAnswer']
export type Status = Schemas['StatusAnswer']
export type Hold = Schemas['HoldAnswer']
export type Limits = Schemas['LimitsAnswer']
export type LimitWindow = Schemas['WindowAnswer']
export type LimitWeek = Schemas['WeekAnswer']
export type QueueEntry = Schemas['QueueEntry']
export type Step = Schemas['StepAnswer']
export type ReviewState = Schemas['ReviewState']
export type Verdict = Schemas['Verdict']
/** An entry of the list of reviews: a pull request with its last review. */
export type ReviewEntry = Schemas['ReviewedPullRequest']
export type ReviewSort = NonNullable<ReviewQuery['sort']>
export type Direction = NonNullable<ReviewQuery['direction']>
export type ReviewPage = Schemas['ReviewPage']
export type Review = Schemas['ReviewAnswer']
export type HistoryEntry = Schemas['HistoryEntry']
export type Attempt = Schemas['AttemptAnswer']
export type Finding = Schemas['FindingAnswer']
export type Choices = Schemas['ChoicesAnswer']
export type OpenPullRequest = Schemas['OpenPullRequest']
export type Repository = Schemas['RepositoryAnswer']
export type Setting = Schemas['Setting']
export type Settings = Schemas['SettingsAnswer']
export type SettingsChange = Schemas['SettingsChange']
export type TeamValues = Schemas['TeamValues']
export type Statistics = Schemas['StatisticsAnswer']
export type ReviewGroup = Schemas['ReviewGroup']
export type LogEntry = Schemas['LogAnswer']
export type LogPage = Schemas['LogPage']
export type Account = Schemas['AccountAnswer']
