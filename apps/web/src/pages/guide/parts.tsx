/** The parts that the pages of the guide are made of. */
import { useEffect, useRef, useState, type ReactNode } from 'react'
import { Link } from 'react-router'
import { Button } from '../../ui/button'
import { Icon } from '../../ui/icon'

export function GuideHead({ title, text }: { title: string; text: string }) {
  useEffect(() => { document.title = `${title} · PR-Agent guide` }, [title])
  return <div className="guide-head"><h1>{title}</h1><p>{text}</p></div>
}

interface Chapter {
  /** the second of the film where it begins */
  at: number
  name: string
  /** stands in place of the number */
  sign?: string
}

/** A film without sound, and buttons that go to its chapters. `label` says what the film shows. It starts by itself, but
 *  not on a device that asks for less motion. */
export function Film({ src, poster, label, chapters }:
  { src: string; poster: string; label: string; chapters: readonly Chapter[] }) {
  const film = useRef<HTMLVideoElement>(null)
  // The browser can refuse to play, for example to save power. The film has its own button for that.
  const play = () => { film.current?.play().catch(() => {}) }
  useEffect(() => {
    if (!matchMedia('(prefers-reduced-motion: reduce)').matches) play()
  }, [])
  const open = (at: number) => {
    if (film.current) film.current.currentTime = at
    play()
  }
  return (
    <>
      <video className="guide-film" ref={film} src={src} poster={poster} aria-label={label}
        controls muted loop playsInline preload="metadata" />
      <div className={`guide-chapters ${chapters.length > 3 ? 'guide-chapters-many' : ''}`} role="group" aria-label="Chapters of the film">
        {chapters.map(({ at, name, sign }, index) => (
          <button type="button" className="guide-choice" key={name} onClick={() => open(at)}>
            <span className={sign ? 'guide-sign' : 'guide-number'} aria-hidden="true">{sign ?? index + 1}</span>{name}
          </button>
        ))}
      </div>
    </>
  )
}

export function Part({ title, text, children }: { title: ReactNode; text?: string; children: ReactNode }) {
  return (
    <section className="guide-part">
      <div><h2>{title}</h2>{text && <p className="muted">{text}</p>}</div>
      {children}
    </section>
  )
}

/** A card with a small picture made of text. */
export function GuideCard({ picture, title, children }: { picture: ReactNode; title: string; children: ReactNode }) {
  return (
    <div className="guide-card">
      <div className="guide-picture">{picture}</div>
      <h3>{title}</h3>
      <p className="muted">{children}</p>
    </div>
  )
}

/** A file to copy. Without `content` there is nothing to copy, and `children` says why. */
export function CodeFile({ name, content, children }: { name: string; content?: string; children?: ReactNode }) {
  return (
    <div className="guide-file">
      <div className="guide-file-head"><span>{name}</span><CopyButton text={content} /></div>
      {content !== undefined && <pre>{content}</pre>}
      {children}
    </div>
  )
}

function CopyButton({ text }: { text?: string }) {
  const [result, setResult] = useState<string>()
  useEffect(() => {
    if (!result) return
    const timer = setTimeout(() => setResult(undefined), 2000)
    return () => clearTimeout(timer)
  }, [result])
  const copy = async () => {
    try { // without HTTPS the browser has no clipboard
      await navigator.clipboard.writeText(text ?? '')
      setResult('Copied')
    } catch {
      setResult('Select and copy')
    }
  }
  return <Button disabled={text === undefined} onClick={() => void copy()}><span aria-live="polite">{result ?? 'Copy'}</span></Button>
}

export function Next({ to, children }: { to: string; children: string }) {
  return (
    <Link to={to} className="guide-next">
      <span><span className="muted">Next</span><b>{children}</b></span><Icon name="back" />
    </Link>
  )
}
