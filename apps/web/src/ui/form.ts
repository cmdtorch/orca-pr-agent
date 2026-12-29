import { useState, type SubmitEvent } from 'react'
import { flushSync } from 'react-dom'
import type { ApiError } from '../api/client'
import { useAction, type ActionOptions } from './action'

type Errors<Name extends string> = Partial<Record<Name, string>>

interface FormOptions<Name extends string, Answer> extends ActionOptions<Answer> {
  /** The names of the fields as the server has them. An error at another field shows in `problem`. */
  fields: readonly Name[]
  /** Finds errors before anything is sent. Only for what the server cannot say, or not in these words. */
  check?: () => Errors<Name>
  send: () => Promise<Answer>
}

export interface Form<Name extends string = string> {
  /** `<TextField error={form.errors.login} />` */
  errors: Errors<Name>
  /** The error that belongs to no field. */
  problem: string | null
  isRunning: boolean
  onSubmit: (event: SubmitEvent<HTMLFormElement>) => void
}

/** The errors of a form that sends one request. A refusal keeps all values, and the first wrong field gets the focus. */
export function useForm<Name extends string, Answer>(
  { fields, check, send, onDone, onFailed, refresh }: FormOptions<Name, Answer>,
): Form<Name> {
  const [errors, setErrors] = useState<Errors<Name>>({})
  const [problem, setProblem] = useState<string | null>(null)
  const show = (form: HTMLFormElement, errors: Errors<Name>, problem: string | null) => {
    flushSync(() => {
      setErrors(errors)
      setProblem(problem)
    })
    form.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus()
  }
  const refused = (form: HTMLFormElement, error: ApiError) => {
    const field = fields.find((name) => name === error.field)
    show(form, field ? { [field]: error.message } as Errors<Name> : {}, field ? null : error.message)
    onFailed?.(error)
  }
  const { run, isRunning } = useAction(
    (form: HTMLFormElement) => send().catch((error: ApiError) => {
      refused(form, error) // also 401: the sign-in says with it that the password is wrong
      throw error
    }),
    { refresh, onDone, onFailed: () => {} },
  )
  const onSubmit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault()
    const form = event.currentTarget
    const found = check?.() ?? {}
    show(form, found, null)
    if (!Object.values(found).some(Boolean)) run(form)
  }
  return { errors, problem, isRunning, onSubmit }
}
