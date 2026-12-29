import { useState } from 'react'
import { createAccount } from '../../api/actions'
import { keys } from '../../api/queries'
import { FormDialog } from '../../ui/dialog'
import { TextField } from '../../ui/fields'
import { useForm } from '../../ui/form'
import { checkNewPassword, NewPasswordField } from './new-password'

export function NewAccountDialog({ onClose }: { onClose: () => void }) {
  const [login, setLogin] = useState('')
  const [password, setPassword] = useState('')
  const form = useForm({
    fields: ['login', 'password'],
    check: () => ({ password: checkNewPassword(password) }),
    send: () => createAccount(login, password),
    refresh: [keys.accounts],
    onDone: onClose,
  })
  return (
    <FormDialog title="New account" submit="Create account" form={form} onClose={onClose}>
      <TextField label="Login" autoComplete="off" autoCapitalize="none" spellCheck={false}
        hint="3 to 32 letters, digits, dots, hyphens or underscores"
        value={login} onChange={setLogin} error={form.errors.login} />
      <NewPasswordField label="Password" value={password} onChange={setPassword} error={form.errors.password} />
    </FormDialog>
  )
}
