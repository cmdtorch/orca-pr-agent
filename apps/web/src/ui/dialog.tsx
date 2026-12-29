/** Dialogs above the page. A page shows one with `{isOpen && <SomeDialog onClose={...} />}`, so its fields are empty when
 *  it opens again. */
import { useId, useLayoutEffect, useRef, type ReactNode } from 'react'
import { useAction, type ActionOptions } from './action'
import { Button } from './button'
import type { Form } from './form'

/** The element <dialog> keeps the focus inside, closes with Escape and gives the focus back at the end. */
export function Dialog({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null)
  const id = useId()
  useLayoutEffect(() => {
    const dialog = ref.current!
    dialog.showModal()
    return () => dialog.close()
  }, [])
  return (
    <dialog ref={ref} aria-labelledby={id}
      onCancel={(event) => {
        if (event.target !== event.currentTarget) return // of a file field, for example
        event.preventDefault()
        onClose()
      }}
      onClose={(event) => { if (!event.currentTarget.open) onClose() }}>
      <h2 id={id}>{title}</h2>
      {children}
    </dialog>
  )
}

interface ConfirmProps<Answer> extends ActionOptions<Answer> {
  /** the question */
  title: string
  /** the text of the button that acts, and of the one that does not */
  confirm: string
  keep: string
  action: () => Promise<Answer>
  onClose: () => void
  children: ReactNode
}

/** Asks before an action. A refusal closes the question and shows as a message, because the page has new data then. */
export function ConfirmDialog<Answer>({ title, confirm, keep, action, onClose, children, ...options }:
  ConfirmProps<Answer>) {
  const { run, isRunning } = useAction(() => action().finally(onClose), options)
  return (
    <Dialog title={title} onClose={onClose}>
      {children}
      <div className="dialog-buttons">
        <Button onClick={onClose}>{keep}</Button>
        <Button tone="primary" disabled={isRunning} onClick={() => run()}>{confirm}</Button>
      </div>
    </Dialog>
  )
}

/** A dialog with fields that sends one request. `form` comes from `useForm`; its `onDone` closes the dialog. */
export function FormDialog({ title, submit, form, onClose, children }:
  { title: string; submit: string; form: Form; onClose: () => void; children: ReactNode }) {
  return (
    <Dialog title={title} onClose={onClose}>
      <form className="dialog-form" noValidate onSubmit={form.onSubmit}>
        {children}
        {form.problem && <p className="problem" role="alert">{form.problem}</p>}
        <div className="dialog-buttons">
          <Button onClick={onClose}>Close</Button>
          <Button type="submit" tone="primary" disabled={form.isRunning}>{submit}</Button>
        </div>
      </form>
    </Dialog>
  )
}
