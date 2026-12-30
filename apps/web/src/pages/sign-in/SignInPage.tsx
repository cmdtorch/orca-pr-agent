import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router'
import { signIn } from '../../api/actions'
import { Brand } from '../../app/brand'
import { setSession } from '../../app/session'
import { Button } from '../../ui/button'
import { TextField } from '../../ui/fields'
import { useForm } from '../../ui/form'
import './sign-in.css'

/** It stands at the address of the wanted page, so this page opens by itself after the sign-in. */
export function SignInPage() {
  const client = useQueryClient()
  const [login, setLogin] = useState('')
  const [password, setPassword] = useState('')
  const element = useRef<HTMLFormElement>(null)
  const form = useForm({
    fields: ['login', 'password'],
    check: () => ({
      login: login ? undefined : 'Enter the login',
      password: password ? undefined : 'Enter the password',
    }),
    send: () => signIn(login, password),
    onDone: (session) => setSession(client, session),
    onFailed: () => {
      setPassword('')
      element.current?.querySelector<HTMLInputElement>('[type=password]')?.focus()
    },
  })
  useEffect(() => { document.title = 'Sign in · PR-Agent Ops' }, [])
  return (
    <main className="sign-in">
      <form className="panel" noValidate ref={element} onSubmit={form.onSubmit}>
        <Brand />
        <h1>Sign in</h1>
        <TextField label="Login" autoComplete="username" autoCapitalize="none" spellCheck={false} autoFocus
          value={login} onChange={setLogin} error={form.errors.login} />
        <TextField label="Password" type="password" autoComplete="current-password"
          value={password} onChange={setPassword} error={form.errors.password} />
        {form.problem && <p className="problem" role="alert">{form.problem}</p>}
        <Button type="submit" tone="primary" disabled={form.isRunning}>Sign in</Button>
        <p className="small muted">Another team lead can set a new password for you.</p>
        <p className="small muted">Does the bot review your code? <Link to="/guide">Read the guide</Link></p>
      </form>
    </main>
  )
}
