/** What the fields of the settings are, and how a value of the server becomes a text in a field and back. */

/** `expressions` and `texts` have one entry on each line: a comma can be a part of an expression. */
export type Kind = 'number' | 'text' | 'switch' | 'effort' | 'model' | 'expressions' | 'texts'

export interface SettingField {
  /** the name of the server */
  name: string
  label: string
  hint?: string
  kind: Kind
}

/** The fields that the common settings and the rules of a repository have in the same words. */
export const COMMON_FIELDS = {
  max_findings: { name: 'max_findings', label: 'Largest number of findings', hint: '1 to 20', kind: 'number' },
  quiet_minutes: {
    name: 'quiet_minutes', label: 'Quiet minutes', hint: '0 to 120. The wait after a new commit.', kind: 'number',
  },
  language: { name: 'language', label: 'Language', hint: 'Language of the review text', kind: 'text' },
  skip_titles: {
    name: 'skip_titles', label: 'Skip titles', hint: 'Regular expressions, one on each line', kind: 'expressions',
  },
} satisfies Record<string, SettingField>

export const EFFORTS: readonly string[] = ['low', 'medium', 'high', 'xhigh', 'max']
export const MODELS: readonly string[] = ['opus', 'sonnet', 'haiku', 'fable']

/** The exact name of a model, after the choice "Other". It can be one of `MODELS` while somebody types. */
export interface OtherModel {
  other: string
}

/** What a field holds. A switch has true or false, a model outside `MODELS` its exact name, every other field a text. */
export type Entry = string | boolean | OtherModel

export function toEntry(kind: Kind, value: unknown): Entry {
  if (kind === 'switch') return value === true
  if (value === null || value === undefined) return ''
  if (kind === 'model' && !MODELS.includes(value as string)) return { other: value as string }
  return Array.isArray(value) ? value.join('\n') : `${value as string | number}`
}

/** The value for the server. It checks nothing, because the server says what is wrong. */
export function toValue(kind: Kind, entry: Entry): unknown {
  if (typeof entry === 'boolean') return entry
  if (typeof entry === 'object') return entry.other.trim()
  const lines = entry.split('\n').filter((line) => line.trim())
  switch (kind) {
    case 'number': return /^-?\d+$/.test(entry.trim()) ? Number(entry) : null
    case 'expressions': return lines // a space can be a part of an expression
    case 'texts': return lines.map((line) => line.trim())
    default: return entry.trim()
  }
}

/** Two entries can mean the same value, for example with an empty line at the end. */
export const isSame = (kind: Kind, one: Entry, other: Entry) =>
  JSON.stringify(toValue(kind, one)) === JSON.stringify(toValue(kind, other))

/** A value inside a sentence. */
export function toText(value: unknown): string {
  if (typeof value === 'boolean') return value ? 'On' : 'Off'
  return Array.isArray(value) ? value.join(', ') || 'None' : `${value as string | number}`
}
