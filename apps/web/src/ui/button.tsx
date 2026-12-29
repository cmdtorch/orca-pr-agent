import type { ButtonHTMLAttributes, ReactNode } from 'react'
import { Link } from 'react-router'
import { useAction, type ActionOptions } from './action'
import { Icon, type IconName } from './icon'

interface Look {
  /** primary: the main action of a page or dialog. danger: it takes something away. text: without a frame */
  tone?: 'primary' | 'danger' | 'text'
  icon?: IconName
}

const look = (tone: Look['tone'], extra = '') => `button ${tone ? `button-${tone}` : ''} ${extra}`

export function Button({ tone, icon, children, className, ...rest }: Look & ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button type="button" className={look(tone, className)} {...rest}>
      {icon && <Icon name={icon} />}
      {children}
    </button>
  )
}

/** A button with only an icon. `label` is its name. */
export function IconButton({ icon, label, className = '', ...rest }:
  { icon: IconName; label: string } & ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button type="button" className={`button button-icon ${className}`} aria-label={label} title={label} {...rest}>
      <Icon name={icon} />
    </button>
  )
}

/** A button that sends one request. It cannot be pressed while the request runs. A refusal shows as a message. */
export function ActionButton<Answer>({ action, refresh, onDone, onFailed, disabled, ...rest }:
  Look & ActionOptions<Answer> & { action: () => Promise<Answer>; disabled?: boolean; children: ReactNode }) {
  const { run, isRunning } = useAction(action, { refresh, onDone, onFailed })
  return <Button {...rest} disabled={disabled || isRunning} onClick={() => run()} />
}

/** A link to a page of the interface that looks like a button. */
export function LinkButton({ to, tone, icon, children }: Look & { to: string; children: ReactNode }) {
  return <Link to={to} className={look(tone)}>{icon && <Icon name={icon} />}{children}</Link>
}

/** A link to another site, for example GitHub, that looks like a button. It opens a new tab. */
export function ExternalButton({ href, tone, children }: Look & { href: string; children: ReactNode }) {
  return <a href={href} target="_blank" rel="noreferrer" className={look(tone)}><Icon name="external" />{children}</a>
}
