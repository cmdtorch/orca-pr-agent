import { TextField } from '../../ui/fields'

const SMALLEST = 12

/** The error of a password that is too short. The server counts whole characters, not their halves as `length` does. */
export const checkNewPassword = (password: string) =>
  [...password].length < SMALLEST ? `The password needs at least ${SMALLEST} characters` : undefined

/** The field for a password that somebody chooses now. */
export function NewPasswordField({ label = 'New password', ...rest }:
  { label?: string; value: string; onChange: (value: string) => void; error?: string }) {
  return (
    <TextField label={label} type="password" autoComplete="new-password" hint={`At least ${SMALLEST} characters`}
      {...rest} />
  )
}
