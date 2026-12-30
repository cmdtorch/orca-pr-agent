/** The form of the common settings and of the rules of one repository. The page puts `SaveButton` into its head and
 *  `SettingsForm` into its `SectionState`. */
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useId, useState } from 'react'
import { changeSettings } from '../../api/actions'
import { keys, settingsQuery } from '../../api/queries'
import type { Setting } from '../../api/types'
import { Badge } from '../badge'
import { ActionButton, Button } from '../button'
import { Switch } from '../fields'
import { useForm } from '../form'
import { useMessages } from '../messages'
import { Card, Skeleton } from '../section'
import { EFFORTS, MODELS, isSame, toEntry, toText, toValue, type Entry, type OtherModel, type SettingField } from './fields'
import './settings-form.css'

type Source = NonNullable<Setting['source']>

const PLACES: Record<Source, string> = {
  config: 'Default',
  server: 'Server settings',
  team_common: 'Common value',
  repository_file: '.pr-review.json',
  team_repository: 'This repository',
  server_repository: 'Server settings', // its part for this repository
}

/** What a team lead entered in a field. */
interface Draft {
  entry: Entry
  /** The server has it. It stays in the field until data newer than of this time is on the page. */
  savedAt?: number
  /** The errors of the form when a model was chosen. They are about the entry before the choice. */
  oldErrors?: object
}

/** The state of the form. `repository` is a name as in "owner/name"; without it, these are the common settings. */
export function useSettingsForm(fields: readonly SettingField[], repository?: string) {
  const id = useId()
  const client = useQueryClient()
  const messages = useMessages()
  const options = settingsQuery(repository)
  const query = useQuery(options)
  const [drafts, setDrafts] = useState<Record<string, Draft>>({})
  const settings = query.data?.settings ?? {}

  const saved = ({ name, kind }: SettingField) => toEntry(kind, settings[name]?.value)
  const entered = (field: SettingField) => {
    const draft = drafts[field.name]
    const isOld = draft?.savedAt !== undefined && draft.savedAt !== query.dataUpdatedAt
    return draft && !isOld ? draft.entry : saved(field)
  }
  const shown = fields.filter(({ name }) => settings[name])
  const changed = shown.filter((field) => !isSame(field.kind, entered(field), saved(field)))

  /** The server has taken these drafts. A field that was changed again since then keeps its new entry. */
  const markSaved = (taken: Record<string, Draft>) => {
    const savedAt = client.getQueryState(options.queryKey)?.dataUpdatedAt
    setDrafts((drafts) => Object.fromEntries(Object.entries(drafts).map(([name, draft]) =>
      [name, draft === taken[name] ? { ...draft, savedAt } : draft])))
  }

  const form = useForm({
    fields: fields.map(({ name }) => name),
    send: async () => {
      const set = Object.fromEntries(changed.map((field) => [field.name, toValue(field.kind, entered(field))]))
      await changeSettings({ set }, repository)
      return drafts
    },
    refresh: [keys.settings],
    onDone: (taken) => {
      markSaved(taken)
      messages.show('Saved')
    },
    onFailed: ({ field, message }) => {
      if (!fields.some(({ name }) => name === field)) messages.fail(message)
    },
  })

  return {
    id,
    query,
    settings,
    shown,
    entered,
    form,
    canSave: changed.length > 0 && !form.isRunning,
    own: (repository === undefined ? 'team_common' : 'team_repository') satisfies Source as Source,
    errorOf: (field: SettingField) =>
      (changed.includes(field) && drafts[field.name]?.oldErrors !== form.errors ? form.errors[field.name] : undefined),
    enter: (field: SettingField, entry: Entry) => {
      const isTyped = typeof entry === 'object' && typeof entered(field) === 'object'
      const isChosen = field.kind === 'model' && !isTyped
      setDrafts((drafts) => ({
        ...drafts,
        [field.name]: { entry, oldErrors: isChosen ? form.errors : drafts[field.name]?.oldErrors },
      }))
    },
    remove: async ({ name }: SettingField) => {
      await changeSettings({ remove: [name] }, repository)
      return drafts[name] ? { [name]: drafts[name] } : {}
    },
    markSaved,
  }
}

type State = ReturnType<typeof useSettingsForm>

/** It stands outside the form, in the head of the page. */
export const SaveButton = ({ state }: { state: State }) =>
  <Button type="submit" form={state.id} tone="primary" disabled={!state.canSave}>Save changes</Button>

/** One line for each setting that the server has. */
export function SettingsForm({ state }: { state: State }) {
  return (
    <form id={state.id} noValidate onSubmit={state.form.onSubmit}>
      {state.shown.map((field) => <SettingLine key={field.name} state={state} field={field} />)}
    </form>
  )
}

function SettingLine({ state, field }: { state: State; field: SettingField }) {
  const id = useId()
  const { value, source, team_value } = state.settings[field.name]!
  const { own } = state
  const error = state.errorOf(field)
  const isOverruled = team_value !== null && source !== own
  const place = source === own && own === 'team_common' ? 'Team leads' : PLACES[source ?? 'config']
  return (
    <div className="setting">
      <div className="setting-name">
        <label id={`${id}-label`} htmlFor={id}>{field.label}</label>
        {field.hint && <span id={`${id}-hint`} className="small muted">{field.hint}</span>}
      </div>
      <div className="setting-value">
        <Control id={id} field={field} entry={state.entered(field)} isEmpty={value === null} isWrong={!!error}
          describedBy={`${id}-hint ${id}-error ${id}-note ${id}-place`}
          onChange={(entry) => state.enter(field, entry)} />
        {error && <span id={`${id}-error`} className="small problem">{error}</span>}
        {isOverruled && (
          <span id={`${id}-note`} className="small muted">Your value {toText(team_value)} is not in use</span>
        )}
      </div>
      <div id={`${id}-place`} className="setting-place">
        <Badge tone={source === own ? 'info' : 'neutral'}>{place}</Badge>
      </div>
      <div className="setting-remove">
        {team_value !== null && (
          <ActionButton tone="text" aria-describedby={`${id}-label`} action={() => state.remove(field)}
            refresh={[keys.settings]} onDone={state.markSaved}>Remove</ActionButton>
        )}
      </div>
    </div>
  )
}

interface ControlProps {
  id: string
  field: SettingField
  entry: Entry
  /** The setting has no value. */
  isEmpty: boolean
  isWrong: boolean
  describedBy: string
  onChange: (entry: Entry) => void
}

/** For a text that is not a sentence. */
const PLAIN = { spellCheck: false, autoCapitalize: 'off', autoComplete: 'off' }

function Control({ id, field: { kind }, entry, isEmpty, isWrong, describedBy, onChange }: ControlProps) {
  if (typeof entry === 'boolean') return <Switch id={id} value={entry} onChange={onChange} />
  const marks = { 'aria-invalid': isWrong || undefined, 'aria-describedby': describedBy }
  if (kind === 'model' || typeof entry === 'object') {
    return <ModelControl id={id} entry={entry} marks={marks} onChange={onChange} />
  }
  const common = {
    id,
    value: entry,
    ...marks,
    onChange: (event: { target: { value: string } }) => onChange(event.target.value),
  }
  if (kind === 'effort') {
    return (
      <select {...common}>
        {!EFFORTS.includes(entry) && <option value={entry} hidden>{entry || 'None'}</option>}
        {EFFORTS.map((effort) => <option key={effort}>{effort}</option>)}
      </select>
    )
  }
  const text = { ...common, ...PLAIN }
  if (kind === 'expressions' || kind === 'texts') {
    return <textarea {...text} rows={entry.split('\n').length} placeholder="None" />
  }
  return <input {...text} inputMode={kind === 'number' ? 'numeric' : undefined} placeholder={isEmpty ? 'None' : undefined} />
}

const OTHER = 'Other'

/** A choice of the models. "Other" has a field for the exact name below it, and an error is about that name. */
function ModelControl({ id, entry, marks, onChange }: Pick<ControlProps, 'id' | 'onChange'> & {
  entry: string | OtherModel
  marks: { 'aria-invalid': true | undefined; 'aria-describedby': string }
}) {
  const isOther = typeof entry === 'object'
  return (
    <>
      <select id={id} {...marks} aria-invalid={isOther ? undefined : marks['aria-invalid']} value={isOther ? OTHER : entry}
        onChange={({ target: { value } }) => onChange(value === OTHER ? { other: '' } : value)}>
        {entry === '' && <option value="" hidden>None</option>}
        {MODELS.map((model) => <option key={model}>{model}</option>)}
        <option>{OTHER}</option>
      </select>
      {isOther && (
        <>
          <label htmlFor={`${id}-other`} className="small muted">Exact name of the model</label>
          <input id={`${id}-other`} {...marks} {...PLAIN} value={entry.other}
            onChange={(event) => onChange({ other: event.target.value })} />
        </>
      )}
    </>
  )
}

/** Placeholders for a card with `lines` settings. */
export function SettingsSkeleton({ lines }: { lines: number }) {
  return (
    <Card flush>
      <div className="card-head"><Skeleton width="140px" height={24} /></div>
      {Array.from({ length: lines }, (_, line) => (
        <div className="setting" key={line}>
          <div className="setting-name"><Skeleton width="45%" /><Skeleton width="70%" /></div>
          <Skeleton height={40} />
          <Skeleton width="90px" height={22} />
        </div>
      ))}
    </Card>
  )
}
