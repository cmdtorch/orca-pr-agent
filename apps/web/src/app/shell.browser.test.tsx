import { screen, waitFor } from '@testing-library/react'
import { beforeEach, expect, test } from 'vitest'
import type {} from '@vitest/browser-playwright' // the types of `cdp`
import { cdp, page, userEvent } from 'vitest/browser'
import { status } from '../test/answers'
import { play, playServer } from '../test/play'
import { openPage } from '../test/render'
import '../ui/styles.css'
import firstTheme from './first-theme.js?raw'

beforeEach(async () => {
  await page.viewport(1280, 900)
  playServer()
})

const menu = () => document.querySelector('aside')!.getBoundingClientRect()

// @scenario web-app :: Navigation on a phone
test('the navigation of a phone slides in and closes', async () => {
  await page.viewport(390, 844)
  play('get', '/status', () => status({ waiting: 4 }))
  openPage('/')
  const button = await screen.findByRole('button', { name: 'Menu' })
  await screen.findByText('Online')
  expect(menu().right).toBeLessThanOrEqual(0)
  expect(screen.queryByRole('link', { name: /Queue/ })).not.toBeInTheDocument() // nobody can reach it with the keyboard

  await userEvent.click(button)
  await waitFor(() => expect(menu().left).toBe(0))
  await userEvent.click(screen.getByRole('link', { name: /Queue/ }))
  expect(await screen.findByRole('heading', { level: 1, name: 'Queue' })).toBeVisible()
  expect(window.location.pathname).toBe('/queue')
  await waitFor(() => expect(menu().right).toBeLessThanOrEqual(0))
  expect(document.documentElement.scrollWidth).toBe(390)
})

test('Escape closes the navigation of a phone', async () => {
  await page.viewport(390, 844)
  openPage('/')
  const button = await screen.findByRole('button', { name: 'Menu' })
  await userEvent.click(button)
  await waitFor(() => expect(menu().left).toBe(0))
  await userEvent.keyboard('{Escape}')
  await waitFor(() => expect(menu().right).toBeLessThanOrEqual(0))
  expect(button).toHaveFocus()
})

test('the navigation is always there on a wide screen', async () => {
  openPage('/')
  expect(await screen.findByRole('link', { name: /Queue/ })).toBeVisible()
  expect(menu().left).toBe(0)
  expect(screen.queryByRole('button', { name: 'Menu' })).not.toBeInTheDocument()
})

const useDevice = (theme: 'light' | 'dark') =>
  cdp().send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: theme }] })

/** Opens the interface as the browser does: first the script in the head of the page, then the pages. */
async function open() {
  const script = document.createElement('script')
  script.textContent = firstTheme
  document.head.append(script)
  script.remove()
  const result = openPage('/')
  await screen.findByRole('button', { name: 'Change theme' })
  return result
}

const [LIGHT, DARK] = ['rgb(246, 250, 255)', 'rgb(15, 20, 24)']
const colour = () => getComputedStyle(document.body).backgroundColor

// @scenario web-app :: First visit
test('the first visit has the theme of the device', async () => {
  await useDevice('light')
  const { unmount } = await open()
  expect(colour()).toBe(LIGHT)
  unmount()
  await useDevice('dark')
  await open()
  expect(colour()).toBe(DARK)
})

// @scenario web-app :: Change of the theme
test('"Change theme" changes the theme at once', async () => {
  await useDevice('dark')
  await open()
  expect(colour()).toBe(DARK)
  await userEvent.click(screen.getByRole('button', { name: 'Change theme' }))
  expect(colour()).toBe(LIGHT)
  await userEvent.click(screen.getByRole('button', { name: 'Change theme' }))
  expect(colour()).toBe(DARK)
})

// @scenario web-app :: Theme after a reload
test('the chosen theme stays after a reload', async () => {
  await useDevice('dark')
  const { unmount } = await open()
  await userEvent.click(screen.getByRole('button', { name: 'Change theme' }))
  unmount()
  delete document.documentElement.dataset.theme // a reload takes everything from the page
  expect(colour()).toBe(DARK)
  await open()
  expect(colour()).toBe(LIGHT)
})
