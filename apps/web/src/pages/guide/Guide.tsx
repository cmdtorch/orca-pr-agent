/** The guide for the developers whose repository the bot reviews. Everybody can open it: it has no data of the product
 *  and asks the server for nothing. */
import { NavLink, Outlet, ScrollRestoration } from 'react-router'
import { changeTheme } from '../../app/theme'
import { IconButton } from '../../ui/button'
import { Icon } from '../../ui/icon'
import './guide.css'

const SECTIONS = [
  { to: '/guide', title: 'How it works' },
  { to: '/guide/findings', title: 'Work with findings' },
  { to: '/guide/setup', title: 'Set up your repository' },
  { to: '/guide/settings', title: 'Settings' },
  { to: '/guide/help', title: 'Something is wrong?' },
]

export function Guide() {
  return (
    <div className="guide">
      <header>
        <div className="brand"><span><Icon name="bot" /></span>PR-Agent guide</div>
        <IconButton icon="theme" label="Change theme" onClick={changeTheme} />
      </header>
      <div className="guide-body">
        <nav aria-label="Sections of the guide">
          {SECTIONS.map(({ to, title }) => <NavLink key={to} to={to} end>{title}</NavLink>)}
        </nav>
        <main><Outlet /></main>
      </div>
      <ScrollRestoration />
    </div>
  )
}
