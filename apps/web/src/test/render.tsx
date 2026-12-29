/** Shows pages in a test. */
import { QueryClientProvider } from '@tanstack/react-query'
import { act, render } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ReactNode } from 'react'
import { MemoryRouter } from 'react-router'
import { vi } from 'vitest'
import { App } from '../app/App'
import { createQueryClient } from '../app/session'
import { MessagesProvider } from '../ui/messages'
import { NOW } from './answers'

/** Stops the clock of the browser at `now`. It goes on by itself, as fast as the real one. */
export function setClock(now: string = NOW): void {
  vi.useFakeTimers({
    now: new Date(now),
    shouldAdvanceTime: true,
    toFake: ['Date', 'setTimeout', 'clearTimeout', 'setInterval', 'clearInterval'],
  })
}

/** Moves the clock on. All refreshes of this time run. */
export async function passTime(seconds: number): Promise<void> {
  await act(() => vi.advanceTimersByTimeAsync(seconds * 1000))
}

const newUser = () =>
  userEvent.setup(vi.isFakeTimers() ? { advanceTimers: (time) => void vi.advanceTimersByTime(time) } : {})

/** Opens the whole interface at an address, as a browser does. First set the clock, then the answers:
 *
 *    setClock()
 *    playServer()
 *    play('get', '/queue', [queueEntry()])
 *    const { user } = openPage('/queue')
 */
export function openPage(address: string) {
  window.history.pushState(null, '', address)
  return { user: newUser(), ...render(<App />) }
}

/** Shows a part of a page alone, with all that the parts of `src/ui/` need. */
export function show(part: ReactNode, address = '/') {
  const client = createQueryClient()
  const inside = (children: ReactNode) => (
    <QueryClientProvider client={client}>
      <MessagesProvider>
        <MemoryRouter initialEntries={[address]}>{children}</MemoryRouter>
      </MessagesProvider>
    </QueryClientProvider>
  )
  const { rerender, ...result } = render(inside(part))
  return { user: newUser(), client, ...result, rerender: (next: ReactNode) => rerender(inside(next)) }
}
