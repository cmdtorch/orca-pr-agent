/** Fields with a label, a hint and an error. The error stands in place of the hint. */
import { useId, type InputHTMLAttributes, type ReactNode, type TextareaHTMLAttributes } from 'react'
import { useQuery } from '@tanstack/react-query'
import { choicesQuery } from '../api/queries'

interface FieldProps {
  label: string
  hint?: ReactNode
  error?: string
}

interface Control {
  id: string
  'aria-invalid': true | undefined
  'aria-describedby': string | undefined
}

/** The frame for a control of any kind: `<Field label="Effort">{(control) => <select {...control} />}</Field>` */
export function Field({ label, hint, error, children }: FieldProps & { children: (control: Control) => ReactNode }) {
  const id = useId()
  const text = error ?? hint
  const describes = text ? `${id}-text` : undefined
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      {children({ id, 'aria-invalid': error ? true : undefined, 'aria-describedby': describes })}
      {text && <span id={describes} className={error ? 'small problem' : 'small muted'}>{text}</span>}
    </div>
  )
}

interface Value<Type = string> {
  value: Type
  onChange: (value: Type) => void
}

type Rest<Attributes> = Omit<Attributes, 'value' | 'onChange' | 'id'>

export function TextField({ label, hint, error, onChange, ...rest }:
  FieldProps & Value & Rest<InputHTMLAttributes<HTMLInputElement>>) {
  return (
    <Field label={label} hint={hint} error={error}>
      {(control) => <input {...rest} {...control} onChange={(event) => onChange(event.target.value)} />}
    </Field>
  )
}

/** A text of several lines. */
export function LinesField({ label, hint, error, onChange, ...rest }:
  FieldProps & Value & Rest<TextareaHTMLAttributes<HTMLTextAreaElement>>) {
  return (
    <Field label={label} hint={hint} error={error}>
      {(control) => <textarea {...rest} {...control} onChange={(event) => onChange(event.target.value)} />}
    </Field>
  )
}

/** A day, as in "2026-12-29". Empty: no day. */
export function DateField(props: FieldProps & Value) {
  return <TextField type="date" max="9999-12-31" {...props} />
}

type Choice = string | { value: string; text: string }

/** `all` is the text of the empty choice, for a filter. A value that is not in the choices is offered too, so the field
 *  always shows what counts. */
export function SelectField({ label, hint, error, all, options, value, onChange }:
  FieldProps & Value & { all?: string; options: readonly Choice[] }) {
  const choices = options.map((option) => (typeof option === 'string' ? { value: option, text: option } : option))
  if (value && !choices.some((choice) => choice.value === value)) choices.unshift({ value, text: value })
  return (
    <Field label={label} hint={hint} error={error}>
      {(control) => (
        <select {...control} value={value} onChange={(event) => onChange(event.target.value)}>
          {all !== undefined && <option value="">{all}</option>}
          {choices.map((choice) => <option key={choice.value} value={choice.value}>{choice.text}</option>)}
        </select>
      )}
    </Field>
  )
}

/** The filter by repository, with every repository that the product knows. */
export function RepositoryFilter(props: Value) {
  const { data } = useQuery(choicesQuery())
  return <SelectField label="Repository" all="All repositories" options={data?.repositories ?? []} {...props} />
}

/** The filter by author, with every author that the product knows. */
export function AuthorFilter(props: Value) {
  const { data } = useQuery(choicesQuery())
  return <SelectField label="Author" all="All authors" options={data?.authors ?? []} {...props} />
}

export function CheckField({ label, value, onChange }: { label: string } & Value<boolean>) {
  return (
    <label className="check">
      <input type="checkbox" checked={value} onChange={(event) => onChange(event.target.checked)} />
      {label}
    </label>
  )
}

/** A switch for on and off. `label` is its name for a screen reader; a visible text can name it with `id`. */
export function Switch({ label, id, value, onChange, disabled }:
  { label?: string; id?: string; disabled?: boolean } & Value<boolean>) {
  return (
    <button type="button" role="switch" className="switch" id={id} aria-label={label} aria-checked={value}
      disabled={disabled} onClick={() => onChange(!value)} />
  )
}

/** One choice out of a few that are all visible, for example the period of the overview. */
export function ChoiceBar({ label, options, value, onChange }:
  { label: string; options: readonly { value: string; text: string }[] } & Value) {
  const id = useId()
  return (
    <div className="field">
      <span id={id} className="field-label">{label}</span>
      <div className="choice-bar" role="group" aria-labelledby={id}>
        {options.map((option) => (
          <button type="button" key={option.value} aria-pressed={option.value === value}
            onClick={() => onChange(option.value)}>{option.text}</button>
        ))}
      </div>
    </div>
  )
}
