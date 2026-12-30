import { screen, waitFor } from '@testing-library/react'
import { beforeEach, expect, test, vi } from 'vitest'
import { noAnswer, play, playServer, refuse } from '../../test/play'
import { openPage, setClock } from '../../test/render'

beforeEach(() => {
  setClock()
  playServer(null)
})

const login = () => screen.getByRole('textbox', { name: 'Login' })
const password = () => screen.getByLabelText('Password')
const button = () => screen.getByRole('button', { name: 'Sign in' })

async function openSignIn(address = '/') {
  const { user } = openPage(address)
  expect(await screen.findByRole('heading', { name: 'Sign in' })).toBeVisible()
  return user
}

// @scenario web-app :: Sign-in on the page
test.each(['/', '/sign-in'])('a correct password opens the overview, from %s', async (address) => {
  const user = await openSignIn(address)
  const sent = play('post', '/session', () => {
    playServer('anna')
    return { login: 'anna' }
  })
  await user.type(login(), 'anna')
  await user.type(password(), 'twelve chars')
  await user.click(button())
  expect(await screen.findByRole('heading', { name: 'Overview' })).toBeVisible()
  expect(screen.getByRole('banner')).toHaveTextContent('anna')
  expect(screen.queryByRole('heading', { name: 'Sign in' })).not.toBeInTheDocument()
  expect(window.location.pathname).toBe('/')
  expect(sent).toEqual([{ path: '/session', query: {}, body: { login: 'anna', password: 'twelve chars' } }])
})

// @scenario developer-guide :: Way from the sign-in page
test.each(['/', '/sign-in'])('a developer without an account finds the guide, from %s', async (address) => {
  vi.spyOn(HTMLMediaElement.prototype, 'play').mockResolvedValue() // jsdom plays no film
  vi.stubGlobal('matchMedia', () => ({ matches: false }))
  const user = await openSignIn(address)
  await user.click(screen.getByRole('link', { name: 'Read the guide' }))
  expect(screen.getByRole('heading', { name: 'How the review bot works' })).toBeVisible()
  expect(window.location.pathname).toBe('/guide')
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

// @scenario web-app :: Wrong password on the page
test('a wrong password keeps the login', async () => {
  const user = await openSignIn()
  play('post', '/session', refuse(401, 'Wrong login or password'))
  await user.type(login(), 'anna')
  await user.type(password(), 'a wrong password{Enter}')
  expect(await screen.findByRole('alert')).toHaveTextContent('Wrong login or password')
  expect(login()).toHaveValue('anna')
  expect(password()).toHaveValue('')
  expect(password()).toHaveFocus()
  await waitFor(() => expect(button()).toBeEnabled())
})

// @scenario web-app :: Too many attempts on the page
test('the page says that there were too many attempts', async () => {
  const user = await openSignIn()
  play('post', '/session', refuse(429, 'Too many attempts. Try again later'))
  await user.type(login(), 'anna')
  await user.type(password(), 'twelve chars{Enter}')
  expect(await screen.findByRole('alert')).toHaveTextContent('Too many attempts. Try again later')
  expect(button()).toBeVisible()
})

// @scenario web-app :: Empty password
test('an empty password is not sent', async () => {
  const user = await openSignIn()
  const sent = play('post', '/session', { login: 'anna' })
  await user.type(login(), 'anna')
  await user.click(button())
  expect(password()).toHaveAccessibleDescription('Enter the password')
  expect(password()).toBeInvalid()
  expect(sent).toEqual([])
})

test('an empty login is not sent, and a server without an answer says so', async () => {
  const user = await openSignIn()
  const sent = play('post', '/session', noAnswer)
  await user.type(password(), 'twelve chars')
  await user.click(button())
  expect(login()).toHaveAccessibleDescription('Enter the login')
  expect(sent).toEqual([])
  await user.type(login(), 'anna')
  await user.click(button())
  expect(await screen.findByRole('alert'))
    .toHaveTextContent('The server did not answer. Check the connection and try again.')
})
