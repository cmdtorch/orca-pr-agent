/** Short messages at the edge of the page, above every section. */
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { Icon } from './icon'

interface Messages {
  /** Says that an action is done, for example "Saved". */
  show: (text: string) => void
  /** Says why an action was refused. It stays longer. */
  fail: (text: string) => void
}

interface Message {
  id: number
  text: string
  isError: boolean
}

const SECONDS = { done: 6, error: 20 }
const MOST = 3

const Context = createContext<Messages>({ show: () => {}, fail: () => {} })

export const useMessages = () => useContext(Context)

export function MessagesProvider({ children }: { children: ReactNode }) {
  const [list, setList] = useState<Message[]>([])
  const next = useRef(1)
  const hide = useCallback((id: number) => setList((list) => list.filter((message) => message.id !== id)), [])
  const messages = useMemo(() => {
    const add = (text: string, isError: boolean) => {
      const message = { id: next.current++, text, isError }
      setList((list) => [...list.filter((other) => other.text !== text), message].slice(-MOST))
    }
    return { show: (text: string) => add(text, false), fail: (text: string) => add(text, true) }
  }, [])
  return (
    <Context value={messages}>
      {children}
      <div className="messages">
        {list.map((message) => <Line key={message.id} message={message} onHide={hide} />)}
      </div>
    </Context>
  )
}

function Line({ message, onHide }: { message: Message; onHide: (id: number) => void }) {
  const { id, text, isError } = message
  useEffect(() => {
    const timer = setTimeout(() => onHide(id), (isError ? SECONDS.error : SECONDS.done) * 1000)
    return () => clearTimeout(timer)
  }, [id, isError, onHide])
  return (
    <div className={`message ${isError ? 'message-error' : ''}`} role={isError ? 'alert' : 'status'}>
      <span>{text}</span>
      <button type="button" className="message-hide" aria-label="Hide the message" onClick={() => onHide(id)}>
        <Icon name="close" />
      </button>
    </div>
  )
}
