/** What the team leads can do. Give these functions to `useAction` or `useForm` of `src/ui/`. */
import { request } from './client'
import { repositoryPath, settingsPath } from './queries'
import type { Account, QueueEntry, Repository, Session, SettingsChange, TeamValues } from './types'

export const signIn = (login: string, password: string) =>
  request<Session>('POST', '/session', { body: { login, password } })
export const signOut = () => request('DELETE', '/session')
export const changeOwnPassword = (present_password: string, new_password: string) =>
  request('PUT', '/password', { body: { present_password, new_password } })

export const requestReview = (repository: string, number: number) =>
  request<QueueEntry>('POST', '/reviews', { body: { repository, number } })
export const repeatReview = (id: number) => request<QueueEntry>('POST', `/reviews/${id}/repeat`)
export const moveToFront = (id: number) => request<QueueEntry>('POST', `/reviews/${id}/move-to-front`)
export const cancelReview = (id: number) => request<QueueEntry>('POST', `/reviews/${id}/cancel`)

export const turnOn = (repository: string) => request<Repository>('POST', `${repositoryPath(repository)}/turn-on`)
export const turnOff = (repository: string) => request<Repository>('POST', `${repositoryPath(repository)}/turn-off`)
/** Changes the common settings, or the rules of one repository. */
export const changeSettings = (change: Partial<SettingsChange>, repository?: string) =>
  request<TeamValues>('PATCH', settingsPath(repository), { body: change })

const accountPath = (login: string) => `/accounts/${encodeURIComponent(login)}`
export const createAccount = (login: string, password: string) =>
  request<Account>('POST', '/accounts', { body: { login, password } })
export const blockAccount = (login: string) => request<Account>('POST', `${accountPath(login)}/block`)
export const unblockAccount = (login: string) => request<Account>('POST', `${accountPath(login)}/unblock`)
export const setPassword = (login: string, new_password: string) =>
  request('PUT', `${accountPath(login)}/password`, { body: { new_password } })
