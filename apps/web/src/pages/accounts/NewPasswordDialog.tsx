import { useState } from 'react'
import { setPassword as sendPassword } from '../../api/actions'
import { FormDialog } from '../../ui/dialog'
import { useForm } from '../../ui/form'
import { useMessages } from '../../ui/messages'
import { checkNewPassword, NewPasswordField } from './new-password'

/** A new password for another team lead. */
export function NewPasswordDialog({ login, onClose }: { login: string; onClose: () => void }) {
  const messages = useMessages()
  const [password, setPassword] = useState('')
  const form = useForm({
    fields: ['new_password'],
    check: () => ({ new_password: checkNewPassword(password) }),
    send: () => sendPassword(login, password),
    onDone: () => {
      onClose()
      messages.show(`${login} has a new password`)
    },
  })
  return (
    <FormDialog title={`New password for ${login}`} submit="Set password" form={form} onClose={onClose}>
      <NewPasswordField value={password} onChange={setPassword} error={form.errors.new_password} />
      <p className="muted">All sessions of {login} end.</p>
    </FormDialog>
  )
}
