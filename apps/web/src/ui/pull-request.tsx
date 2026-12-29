import type { ReactNode } from 'react'
import { Link } from 'react-router'

/** The name of a pull request as a link, and its title. `to` is a page of the interface, `href` is on GitHub. The page
 *  `to` finds `state` in `useLocation()`. */
export function PullRequestName({ repository, number, title, to, href, state }:
  { repository: string; number: number; title: string }
  & ({ to: string; state?: unknown; href?: never } | { href: string; to?: never; state?: never })) {
  const name: ReactNode = `${repository} #${number}`
  return (
    <div className="pull-request">
      {to !== undefined ? <Link to={to} state={state} className="mono">{name}</Link>
        : <a href={href} target="_blank" rel="noreferrer" className="mono">{name}</a>}
      <span>{title}</span>
    </div>
  )
}
