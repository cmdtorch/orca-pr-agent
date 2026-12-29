/** Runs before each test file, in jsdom and in Chromium. */
import '@testing-library/jest-dom/vitest'
import { cleanup } from '@testing-library/react'
import { afterAll, afterEach, beforeAll, vi } from 'vitest'
import { server } from './server'

addDialogs()

beforeAll(async () => {
  server.configure({
    onUnhandledFrame: 'error', // no test reaches a real server
    context: { quiet: true }, // the text about each request takes long and hides the errors
  })
  await server.enable()
})

afterEach(() => {
  cleanup()
  server.resetHandlers()
  vi.useRealTimers()
  localStorage.clear()
  delete document.documentElement.dataset.theme
})

afterAll(() => server.disable())

/** jsdom has the element <dialog> without its methods. This is the part of the browser that the dialogs use. */
function addDialogs() {
  const dialog = HTMLDialogElement.prototype
  if (typeof dialog.showModal === 'function') return
  const opened: HTMLDialogElement[] = []
  dialog.showModal = function () {
    this.open = true
    opened.push(this)
    this.querySelector<HTMLElement>('[autofocus], input, select, textarea, button')?.focus()
  }
  dialog.close = function () {
    if (!this.open) return
    this.open = false
    opened.splice(opened.indexOf(this), 1)
    this.dispatchEvent(new Event('close'))
  }
  document.addEventListener('keydown', (event) => {
    const last = opened.at(-1)
    if (event.key === 'Escape' && last?.dispatchEvent(new Event('cancel', { cancelable: true }))) last.close()
  })
}
