import { screen, waitFor, within } from '@testing-library/react'
import { beforeEach, expect, test, vi } from 'vitest'
import type { Account } from '../../api/types'
import { account } from '../../test/answers'
import { play, playServer, refuse, type Sent } from '../../test/play'
import { openPage, passTime, setClock, show } from '../../test/render'
import { ChangePasswordDialog } from './ChangePasswordDialog'

const TWELVE = 'twelve chars'
const ELEVEN = 'eleven char'
const TOO_SHORT = 'The password needs at least 12 characters'

let all: Account[]
let changes: Record<'create' | 'block' | 'unblock' | 'password' | 'own', Sent[]>

/** Plays the accounts as the server keeps them. */
beforeEach(() => {
  setClock()
  playServer()
  all = [
    account(),
    account({ login: 'irina', last_sign_in_at: '2026-12-23T17:05:00Z' }),
    account({ login: 'oleg', state: 'blocked', last_sign_in_at: '2026-12-02T11:31:00Z' }),
    account({ login: 'pavel', last_sign_in_at: '2026-12-29T10:20:00Z' }),
  ]
  const setState = (state: Account['state']) => ({ path }: Sent) => {
    const found = all.find(({ login }) => path.split('/')[2] === login)!
    all = all.map((other) => (other === found ? { ...found, state } : other))
    return { ...found, state }
  }
  play('get', '/accounts', () => all)
  changes = {
    create: play('post', '/accounts', ({ body }: Sent) => {
      const created = account({ login: (body as { login: string }).login, last_sign_in_at: null })
      all = [...all, created]
      return created
    }),
    block: play('post', '/accounts/:login/block', setState('blocked')),
    unblock: play('post', '/accounts/:login/unblock', setState('active')),
    password: play('put', '/accounts/:login/password', undefined),
    own: play('put', '/password', undefined),
  }
})

const table = () => screen.getByRole('table', { name: 'Accounts' })
const row = (login: string) => within(table()).getByRole('row', { name: new RegExp(`^${login}\\b`) })
const buttons = (login: string) => within(row(login)).getAllByRole('button').map((button) => button.textContent)
const button = (login: string, name: string) => within(row(login)).getByRole('button', { name })
const dialog = () => within(screen.getByRole('dialog'))
const noDialog = () => waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
const title = (name: string) => within(table()).getByRole('columnheader', { name })
const sortBy = (name: string) => within(title(name)).getByRole('button', { name })
const search = () => screen.getByRole('searchbox', { name: 'Search' })
const state = () => screen.getByRole('combobox', { name: 'State' })
/** The logins in the list, from the top. */
const logins = () => within(table()).getAllByRole('row').slice(1)
  .map((row) => within(row).getAllByRole('cell')[0]!.textContent.replace(' You', ''))
const NOTHING = { create: [], block: [], unblock: [], password: [], own: [] }

async function openAccounts() {
  const { user } = openPage('/accounts')
  await screen.findByRole('table', { name: 'Accounts' })
  return user
}

/** The three dialogs with fields: how each opens, its title, its button and its fields. */
const DIALOGS = [
  { title: 'New account', submit: 'Create account', fields: ['Login', 'Password'],
    open: () => screen.getByRole('button', { name: 'New account' }) },
  { title: 'New password for pavel', submit: 'Set password', fields: ['New password'],
    open: () => button('pavel', 'New password') },
  { title: 'Change your password', submit: 'Change password', fields: ['Present password', 'New password'],
    open: () => button('anna', 'Change password') },
]

test('the list has the state and the last sign-in of each account', async () => {
  await openAccounts()
  expect(screen.getByRole('heading', { name: '4 accounts' })).toBeVisible()
  const texts = within(table()).getAllByRole('row').slice(1)
    .map((row) => within(row).getAllByRole('cell').slice(0, 3).map((cell) => cell.textContent))
  expect(texts).toEqual([
    ['anna You', 'Active', 'Today, 08:47'],
    ['irina', 'Active', '23 Dec, 17:05'],
    ['oleg', 'Blocked', '2 Dec, 11:31'],
    ['pavel', 'Active', 'Today, 10:20'],
  ])
  expect(buttons('pavel')).toEqual(['New password', 'Block'])
  expect(buttons('oleg')).toEqual(['New password', 'Unblock'])
})

// @scenario management-pages :: Create an account on the page
test('a new account is in the list', async () => {
  const user = await openAccounts()
  await user.click(screen.getByRole('button', { name: 'New account' }))
  await user.type(dialog().getByLabelText('Login'), 'ivan')
  await user.type(dialog().getByLabelText('Password'), TWELVE)
  await user.click(dialog().getByRole('button', { name: 'Create account' }))
  await noDialog()
  await waitFor(() => expect(row('ivan')).toBeVisible())
  expect(within(row('ivan')).getAllByRole('cell').slice(0, 3).map((cell) => cell.textContent))
    .toEqual(['ivan', 'Active', 'Never'])
  expect(changes).toEqual({
    ...NOTHING, create: [{ path: '/accounts', query: {}, body: { login: 'ivan', password: TWELVE } }],
  })
})

// @scenario management-pages :: Own account in the list
test('the own account has only the change of the own password', async () => {
  const user = await openAccounts()
  expect(within(row('anna')).getByText('You')).toBeVisible()
  expect(within(table()).getAllByText('You')).toHaveLength(1)
  expect(buttons('anna')).toEqual(['Change password'])
  await user.click(button('anna', 'Change password'))
  expect(screen.getByRole('dialog', { name: 'Change your password' })).toBeVisible()
})

// @scenario management-pages :: Wrong login on the page
// @scenario management-pages :: Login is taken
test.each([
  ['an na', 422, 'A login has 3 to 32 letters, digits, dots, hyphens or underscores'],
  ['pavel', 409, 'This login exists already'],
])('the login %s is refused with %i at its field', async (login, status, text) => {
  const sent = play('post', '/accounts', refuse(status, text, 'login'))
  const user = await openAccounts()
  await user.click(screen.getByRole('button', { name: 'New account' }))
  await user.type(dialog().getByLabelText('Login'), login)
  await user.type(dialog().getByLabelText('Password'), TWELVE)
  await user.click(dialog().getByRole('button', { name: 'Create account' }))
  await waitFor(() => expect(dialog().getByLabelText('Login')).toHaveAccessibleDescription(text))
  expect(dialog().getByLabelText('Login')).toBeInvalid()
  expect(dialog().getByLabelText('Login')).toHaveValue(login)
  expect(dialog().getByLabelText('Password')).toBeValid()
  expect(screen.getByRole('dialog', { name: 'New account' })).toBeVisible()
  expect(sent).toEqual([{ path: '/accounts', query: {}, body: { login, password: TWELVE } }])
  expect(within(table()).getAllByRole('row')).toHaveLength(5)
})

// @scenario management-pages :: Short password on the page
test.each(DIALOGS)('a short password is not sent: $title', async ({ open, submit, fields }) => {
  const user = await openAccounts()
  await user.click(open())
  if (fields.length > 1) await user.type(dialog().getByLabelText(fields[0]!), 'some-text')
  const password = dialog().getByLabelText(fields.at(-1)!)
  await user.type(password, ELEVEN)
  await user.click(dialog().getByRole('button', { name: submit }))
  expect(password).toHaveAccessibleDescription(TOO_SHORT)
  expect(password).toBeInvalid()
  expect(password).toHaveFocus()
  if (fields.length > 1) expect(dialog().getByLabelText(fields[0]!)).toBeValid()
  expect(changes).toEqual(NOTHING)
})

test('a character outside of the basic plane counts once, as on the server', async () => {
  const user = await openAccounts()
  await user.click(button('pavel', 'New password'))
  await user.type(dialog().getByLabelText('New password'), '𝒶'.repeat(11))
  await user.click(dialog().getByRole('button', { name: 'Set password' }))
  expect(dialog().getByLabelText('New password')).toHaveAccessibleDescription(TOO_SHORT)
  expect(changes).toEqual(NOTHING)
})

// @scenario management-pages :: Block an account on the page
test('a block asks first', async () => {
  const user = await openAccounts()
  const ask = async () => {
    await user.click(button('pavel', 'Block'))
    expect(screen.getByRole('dialog', { name: 'Block pavel?' })).toBeVisible()
    expect(dialog().getByText('pavel is signed out at once and cannot sign in again.')).toBeVisible()
  }
  await ask()
  await user.click(dialog().getByRole('button', { name: 'Keep it active' }))
  await noDialog()
  expect(within(row('pavel')).getByText('Active')).toBeVisible()
  expect(changes).toEqual(NOTHING)

  await ask()
  await user.click(dialog().getByRole('button', { name: 'Block' }))
  await noDialog()
  await waitFor(() => expect(within(row('pavel')).getByText('Blocked')).toBeVisible())
  expect(buttons('pavel')).toEqual(['New password', 'Unblock'])
  expect(within(row('irina')).getByText('Active')).toBeVisible()
  expect(changes).toEqual({ ...NOTHING, block: [{ path: '/accounts/pavel/block', query: {}, body: undefined }] })
})

// @scenario management-pages :: Unblock an account on the page
test('an unblock does not ask', async () => {
  const user = await openAccounts()
  await user.click(button('oleg', 'Unblock'))
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  await waitFor(() => expect(within(row('oleg')).getByText('Active')).toBeVisible())
  expect(buttons('oleg')).toEqual(['New password', 'Block'])
  expect(changes).toEqual({ ...NOTHING, unblock: [{ path: '/accounts/oleg/unblock', query: {}, body: undefined }] })
})

// @scenario management-pages :: New password on the page
test('a team lead gives another one a new password', async () => {
  const user = await openAccounts()
  await user.click(button('pavel', 'New password'))
  await user.type(dialog().getByLabelText('New password'), TWELVE)
  await user.click(dialog().getByRole('button', { name: 'Set password' }))
  expect((await screen.findByText('pavel has a new password')).closest('[role=status]')).toBeVisible()
  await noDialog()
  expect(changes).toEqual({
    ...NOTHING, password: [{ path: '/accounts/pavel/password', query: {}, body: { new_password: TWELVE } }],
  })
})

// @scenario management-pages :: Close a dialog of the accounts
test.each(DIALOGS)('a closed dialog forgets its values: $title', async ({ title, open, fields }) => {
  const user = await openAccounts()
  const before = table().textContent
  await user.click(open())
  expect(screen.getByRole('dialog', { name: title })).toBeVisible()
  for (const field of fields) await user.type(dialog().getByLabelText(field), TWELVE)
  await user.click(dialog().getByRole('button', { name: 'Close' }))
  await noDialog()
  expect(table().textContent).toBe(before)
  expect(changes).toEqual(NOTHING)

  await user.click(open())
  for (const field of fields) expect(dialog().getByLabelText(field)).toHaveValue('')
})

// @scenario management-pages :: Change the own password
test('the login in the header opens the change of the own password', async () => {
  const { user } = openPage('/log')
  await user.click(await screen.findByRole('button', { name: 'anna' }))
  await user.type(dialog().getByLabelText('Present password'), 'present password')
  await user.type(dialog().getByLabelText('New password'), TWELVE)
  await user.click(dialog().getByRole('button', { name: 'Change password' }))
  expect((await screen.findByText('Your password was changed')).closest('[role=status]')).toBeVisible()
  await noDialog()
  expect(changes).toEqual({
    ...NOTHING,
    own: [{ path: '/password', query: {}, body: { present_password: 'present password', new_password: TWELVE } }],
  })
  expect(screen.getByRole('button', { name: 'anna' })).toBeVisible()
  expect(screen.getByRole('heading', { level: 1, name: 'Log' })).toBeVisible()
  expect(window.location.pathname + window.location.search).toBe('/log')
})

// @scenario management-pages :: Present password is wrong
test('a wrong present password shows at its field', async () => {
  const sent = play('put', '/password', refuse(422, 'The present password is wrong', 'present_password'))
  const { user } = openPage('/log')
  await user.click(await screen.findByRole('button', { name: 'anna' }))
  await user.type(dialog().getByLabelText('Present password'), 'a wrong one')
  await user.type(dialog().getByLabelText('New password'), TWELVE)
  await user.click(dialog().getByRole('button', { name: 'Change password' }))
  await waitFor(() => expect(dialog().getByLabelText('Present password'))
    .toHaveAccessibleDescription('The present password is wrong'))
  expect(dialog().getByLabelText('Present password')).toBeInvalid()
  expect(dialog().getByLabelText('New password')).toBeValid()
  expect(screen.getByRole('dialog', { name: 'Change your password' })).toBeVisible()
  expect(sent).toEqual([
    { path: '/password', query: {}, body: { present_password: 'a wrong one', new_password: TWELVE } },
  ])
  expect(screen.queryByText('Your password was changed')).not.toBeInTheDocument()
})

test('the browser knows which password each field takes', async () => {
  const user = await openAccounts()
  const kinds = []
  for (const { open } of DIALOGS) {
    await user.click(open())
    kinds.push([...screen.getByRole('dialog').querySelectorAll('input')]
      .map((input) => [input.type, input.autocomplete]))
    await user.click(dialog().getByRole('button', { name: 'Close' }))
  }
  expect(kinds).toEqual([
    [['text', 'off'], ['password', 'new-password']],
    [['password', 'new-password']],
    [['password', 'current-password'], ['password', 'new-password']],
  ])
})

test('nothing of a changed password is kept', async () => {
  const onClose = vi.fn()
  const { user, client, rerender } = show(<ChangePasswordDialog onClose={onClose} />)
  await user.type(dialog().getByLabelText('Present password'), 'present password')
  await user.type(dialog().getByLabelText('New password'), TWELVE)
  await user.click(dialog().getByRole('button', { name: 'Change password' }))
  await waitFor(() => expect(onClose).toHaveBeenCalledOnce())
  rerender(null)
  await waitFor(() => expect(client.getMutationCache().getAll()).toEqual([]))
  expect(changes.own).toHaveLength(1)
})

// @scenario management-pages :: Search an account
test('the search finds a part of the login in any letter case', async () => {
  all = [account({ login: 'anna' }), account({ login: 'pavel' })]
  const user = await openAccounts()
  expect(search()).toHaveAttribute('placeholder', 'Login')
  await user.type(search(), 'AN')
  await passTime(0.3)
  expect(logins()).toEqual(['anna'])
  expect(screen.getByRole('heading', { name: '1 account' })).toBeVisible()
})

// @scenario management-pages :: Blocked accounts
test('"Blocked" holds only the blocked accounts', async () => {
  const user = await openAccounts()
  expect(within(state()).getAllByRole('option').map((option) => option.textContent))
    .toEqual(['All states', 'Active', 'Blocked'])
  await user.selectOptions(state(), 'Blocked')
  expect(logins()).toEqual(['oleg'])
  expect(screen.getByRole('heading', { name: '1 account' })).toBeVisible()
  await user.selectOptions(state(), 'Active')
  expect(logins()).toEqual(['anna', 'irina', 'pavel'])
})

// @scenario list-controls :: Sort the accounts
test('"Last sign-in" shows the newest first, and who never signed in last', async () => {
  all = [account({ login: 'boris', last_sign_in_at: null }), ...all].reverse()
  const user = await openAccounts()
  expect(logins()).toEqual(['anna', 'boris', 'irina', 'oleg', 'pavel'])
  expect(title('Login')).toHaveAttribute('aria-sort', 'ascending')
  await user.click(sortBy('Last sign-in'))
  expect(logins()).toEqual(['pavel', 'anna', 'irina', 'oleg', 'boris'])
  expect(title('Last sign-in')).toHaveAttribute('aria-sort', 'descending')
  await user.click(sortBy('Last sign-in'))
  expect(logins()).toEqual(['oleg', 'irina', 'anna', 'pavel', 'boris'])
  await user.click(sortBy('State'))
  expect(logins().at(-1)).toBe('oleg')
  await user.click(sortBy('State'))
  expect(logins()[0]).toBe('oleg')
})

// @scenario list-controls :: Pages of the repositories and accounts
test('55 accounts stand on two pages', async () => {
  all = Array.from({ length: 55 }, (_, index) => account({ login: `lead-${String(index + 1).padStart(2, '0')}` }))
  const user = await openAccounts()
  expect(logins()).toHaveLength(50)
  await user.click(screen.getByRole('button', { name: 'Next' }))
  expect(logins()).toEqual(['lead-51', 'lead-52', 'lead-53', 'lead-54', 'lead-55'])
  expect(screen.getByText('51–55 of 55')).toBeVisible()
  expect(screen.getByRole('heading', { name: '55 accounts' })).toBeVisible()
})

// @scenario list-controls :: Nothing matches
test('without a match the page offers to clear the search and the filter', async () => {
  const user = await openAccounts()
  await user.selectOptions(state(), 'Blocked')
  await user.type(search(), 'anna')
  await passTime(0.3)
  expect(screen.getByRole('heading', { name: 'No accounts found' })).toBeVisible()
  expect(screen.getByText('Nothing matches the search and the filters.')).toBeVisible()
  expect(screen.queryByRole('table')).not.toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'New account' })).toBeVisible()
  await user.click(screen.getByRole('button', { name: 'Clear filters' }))
  expect(logins()).toEqual(['anna', 'irina', 'oleg', 'pavel'])
  expect(search()).toHaveValue('')
  expect(state()).toHaveValue('')
})
