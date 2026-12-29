import { useState } from 'react'
import { changeOwnPassword } from '../../api/actions'
import { FormDialog } from '../../ui/dialog'
import { TextField } from '../../ui/fields'
import { useForm } from '../../ui/form'
import { useMessages } from '../../ui/messages'
import { checkNewPassword, NewPasswordField } from './new-password'

/** The change of the own password. The header of every page opens it, and the list of the accounts. */
export function ChangePasswordDialog({ onClose }: { onClose: () => void }) {
  const messages = useMessages()
  const [present, setPresent] = useState('')
  const [password, setPassword] = useState('')
  const form = useForm({
    fields: ['present_password', 'new_password'],
    check: () => ({ new_password: checkNewPassword(password) }),
    send: () => changeOwnPassword(present, password),
    onDone: () => {
      onClose()
      messages.show('Your password was changed')
    },
  })
  return (
    <FormDialog title="Change your password" submit="Change password" form={form} onClose={onClose}>
      <TextField label="Present password" type="password" autoComplete="current-password"
        value={present} onChange={setPresent} error={form.errors.present_password} />
      <NewPasswordField value={password} onChange={setPassword} error={form.errors.new_password} />
      <p className="muted">Your other sessions end.</p>
    </FormDialog>
  )
}
