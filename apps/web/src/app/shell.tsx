/** The frame of all pages after the sign-in: navigation, state of the bot, header. */
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState, type ReactNode } from 'react'
import { NavLink, useNavigate } from 'react-router'
import { signOut } from '../api/actions'
import { statusQuery } from '../api/queries'
import type { Status } from '../api/types'
import { ChangePasswordDialog } from '../pages/accounts/ChangePasswordDialog'
import { useAction } from '../ui/action'
import { Button, IconButton } from '../ui/button'
import { formatAgo, formatClock } from '../ui/format'
import { Icon, type IconName } from '../ui/icon'
import { useNow } from '../ui/now'
import { Brand } from './brand'
import { setSession, useLogin } from './session'
import { changeTheme } from './theme'

const SECTIONS: { to: string; title: string; icon: IconName }[] = [
  { to: '/', title: 'Overview', icon: 'overview' },
  { to: '/queue', title: 'Queue', icon: 'queue' },
  { to: '/reviews', title: 'Reviews', icon: 'reviews' },
  { to: '/pull-requests', title: 'Pull requests', icon: 'pullRequests' },
  { to: '/repositories', title: 'Repositories', icon: 'repositories' },
  { to: '/subscription', title: 'Subscription', icon: 'subscription' },
  { to: '/log', title: 'Log', icon: 'log' },
  { to: '/settings', title: 'Settings', icon: 'settings' },
  { to: '/accounts', title: 'Accounts', icon: 'account' },
]

export function Shell({ children }: { children: ReactNode }) {
  const [menuIsOpen, setMenuIsOpen] = useState(false)
  const menuButton = useRef<HTMLButtonElement>(null)
  const { data: status } = useQuery(statusQuery())
  const close = () => setMenuIsOpen(false)

  useEffect(() => {
    if (!menuIsOpen) return
    const onKey = (event: KeyboardEvent) => {
      if (event.key !== 'Escape') return
      setMenuIsOpen(false)
      menuButton.current?.focus()
    }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [menuIsOpen])

  return (
    <div className={`shell ${menuIsOpen ? 'menu-open' : ''}`}>
      <div className="veil" onClick={close} />
      <aside id="menu">
        <div>
          <Brand />
          <nav aria-label="Sections">
            {SECTIONS.map(({ to, title, icon }) => (
              <NavLink key={to} to={to} end={to === '/'} onClick={close}>
                <Icon name={icon} />{title}
                {to === '/queue' && !!status?.waiting && <span className="badge badge-neutral">{status.waiting}</span>}
              </NavLink>
            ))}
          </nav>
        </div>
        <WorkerState worker={status?.worker} />
      </aside>
      <div className="page">
        <header>
          <div className="row">
            <button type="button" ref={menuButton} className="button button-icon menu-button" aria-label="Menu"
              aria-controls="menu" aria-expanded={menuIsOpen} onClick={() => setMenuIsOpen(!menuIsOpen)}>
              <Icon name="menu" />
            </button>
            <Clock />
          </div>
          <div className="row">
            <IconButton icon="theme" label="Change theme" onClick={changeTheme} />
            <OwnAccount />
          </div>
        </header>
        <main>{children}</main>
      </div>
    </div>
  )
}

function Clock() {
  return <span className="mono muted">{formatClock(useNow())} UTC</span>
}

const NO_SIGN_OF_LIFE = 2 * 60 * 1000

/** The server says whether the worker is online. Between two answers the page counts on by the same rule. */
function WorkerState({ worker }: { worker: Status['worker'] | undefined }) {
  const now = useNow()
  const last = worker?.last_sign_of_life
  const isOnline = worker?.state === 'online' && !!last && now - Date.parse(last) < NO_SIGN_OF_LIFE
  return (
    <section className="worker" aria-label="Worker">
      <div className="between">
        <span className="small muted">Worker</span>
        <span className={`dot ${worker ? (isOnline ? 'dot-ok' : 'dot-bad') : ''}`} />
      </div>
      <span>{worker ? (isOnline ? 'Online' : 'Offline') : 'Unknown'}</span>
      <span className="small muted">
        {!worker ? 'The server has not answered yet'
          : last ? `Last sign of life ${formatAgo(last, now)}` : 'No sign of life yet'}
      </span>
    </section>
  )
}

function OwnAccount() {
  const login = useLogin()
  const client = useQueryClient()
  const navigate = useNavigate()
  const [changesPassword, setChangesPassword] = useState(false)
  const end = useAction(signOut, {
    onDone: () => {
      setSession(client, null)
      void navigate('/sign-in')
    },
  })
  return (
    <>
      {login && <Button icon="account" className="own-account" onClick={() => setChangesPassword(true)}>{login}</Button>}
      <IconButton icon="signOut" label="Sign out" disabled={end.isRunning} onClick={() => end.run()} />
      {changesPassword && <ChangePasswordDialog onClose={() => setChangesPassword(false)} />}
    </>
  )
}
