import { screen, waitFor, within } from '@testing-library/react'
import { beforeEach, expect, test } from 'vitest'
import type { Settings } from '../../api/types'
import { setting, settings } from '../../test/answers'
import { play, playServer, refuse } from '../../test/play'
import { openPage, setClock } from '../../test/render'

/** Every setting with the default value, except the given ones. */
const common = (fields: Settings['settings'] = {}) => settings({
  max_parallel: setting(2),
  quiet_minutes: setting(1),
  max_findings: setting(10),
  min_confidence: setting(7),
  language: setting('English'),
  model: setting('opus'),
  effort: setting('high'),
  skip_titles: setting(['^\\[?wip\\b']),
  approve_others: setting(false, { read_only: true }),
  approve_max_changed_lines: setting(500, { read_only: true }),
  approve_needs_ci: setting(true, { read_only: true }),
  approve_block_sensitive: setting(['Migrations', 'Dependencies', 'CI and deployment'], { read_only: true }),
  ...fields,
})
const own = (value: unknown) => setting(value, { source: 'team_common', team_value: value })

beforeEach(() => {
  setClock()
  playServer()
})

/** The server has `before`, and after an accepted change `after`. The list has the requests for the change. */
function playSettings(before: Settings, after = before) {
  let now = before
  play('get', '/settings', () => now)
  return play('patch', '/settings', () => {
    now = after
    return { team_values: {} }
  })
}

async function openSettings() {
  const { user } = openPage('/settings')
  await screen.findByRole('textbox', { name: 'Language' })
  return user
}

const field = (name: string) => screen.getByLabelText<HTMLInputElement>(name)
const row = (name: string) => within(field(name).closest<HTMLElement>('.setting')!)
const place = (name: string) => field(name).closest('.setting')!.querySelector('.badge')!.textContent
const saveButton = () => screen.getByRole('button', { name: 'Save changes' })
const change = (set: Record<string, unknown>) => ({ path: '/settings', query: {}, body: { set } })

// @scenario management-pages :: Save a common setting
test('a changed setting is saved', async () => {
  const sent = playSettings(common(), common({ max_parallel: own(3) }))
  const user = await openSettings()
  expect(saveButton()).toBeDisabled()
  await user.clear(field('Reviews at one time'))
  await user.type(field('Reviews at one time'), '3')
  await user.click(saveButton())
  expect(await screen.findByText('Saved')).toBeVisible()
  await waitFor(() => expect(place('Reviews at one time')).toBe('Team leads'))
  expect(field('Reviews at one time')).toHaveValue('3')
  expect(sent).toEqual([change({ max_parallel: 3 })])
})

// @scenario management-pages :: Save the text settings
test('the text settings are saved', async () => {
  const sent = playSettings(common(),
    common({ language: own('German'), model: own('sonnet'), skip_titles: own(['^wip', '^draft']) }))
  const user = await openSettings()
  await user.clear(field('Language'))
  await user.type(field('Language'), 'German')
  await user.clear(field('Model'))
  await user.type(field('Model'), 'sonnet')
  await user.clear(field('Skip titles'))
  await user.type(field('Skip titles'), '^wip{Enter}^draft')
  await user.click(saveButton())
  expect(await screen.findByText('Saved')).toBeVisible()
  await waitFor(() => expect(place('Language')).toBe('Team leads'))
  expect(place('Model')).toBe('Team leads')
  expect(place('Skip titles')).toBe('Team leads')
  expect(field('Language')).toHaveValue('German')
  expect(field('Model')).toHaveValue('sonnet')
  expect(field('Skip titles')).toHaveValue('^wip\n^draft')
  expect(sent).toEqual([change({ language: 'German', model: 'sonnet', skip_titles: ['^wip', '^draft'] })])
})

// @scenario management-pages :: Choose the effort
test('the effort has five choices', async () => {
  const sent = playSettings(common(), common({ effort: own('max') }))
  const user = await openSettings()
  expect(field('Effort')).toHaveValue('high')
  expect(within(field('Effort')).getAllByRole('option').map((option) => option.textContent))
    .toEqual(['low', 'medium', 'high', 'xhigh', 'max'])
  await user.selectOptions(field('Effort'), 'max')
  await user.click(saveButton())
  await waitFor(() => expect(place('Effort')).toBe('Team leads'))
  expect(field('Effort')).toHaveValue('max')
  expect(sent).toEqual([change({ effort: 'max' })])
})

test('an effort that is no choice shows as it is', async () => {
  playSettings(common({ effort: setting('ultra', { source: 'server' }) }))
  await openSettings()
  expect(field('Effort')).toHaveValue('ultra')
  expect(within(field('Effort')).getAllByRole('option').map((option) => option.textContent))
    .toEqual(['low', 'medium', 'high', 'xhigh', 'max'])
})

// @scenario management-pages :: Remove a common setting
test('"Remove" gives the value of the server settings back', async () => {
  const sent = playSettings(common({ max_parallel: own(4) }), common({ max_parallel: setting(1, { source: 'server' }) }))
  const user = await openSettings()
  expect(place('Reviews at one time')).toBe('Team leads')
  await user.click(screen.getByRole('button', { name: 'Remove' }))
  await waitFor(() => expect(place('Reviews at one time')).toBe('Server settings'))
  expect(field('Reviews at one time')).toHaveValue('1')
  expect(screen.queryByRole('button', { name: 'Remove' })).not.toBeInTheDocument()
  expect(sent).toEqual([{ path: '/settings', query: {}, body: { remove: ['max_parallel'] } }])
})

// @scenario management-pages :: Wrong common setting
// @scenario management-pages :: Wrong model on the page
test.each([
  ['Reviews at one time', '11', { max_parallel: 11 }, '`max_parallel` must be a whole number from 1 to 10'],
  ['Model', 'my model', { model: 'my model' },
    '`model` must have 1 to 100 letters, digits, dots and hyphens, and start with a letter'],
])('a wrong value: %s', async (name, text, set, error) => {
  playSettings(common())
  const sent = play('patch', '/settings', refuse(422, error, Object.keys(set)[0]))
  const user = await openSettings()
  await user.clear(field(name))
  await user.type(field(name), text)
  await user.click(saveButton())
  expect(await row(name).findByText(error)).toBeVisible()
  expect(field(name)).toBeInvalid()
  expect(field(name)).toHaveValue(text)
  expect(place(name)).toBe('Default')
  expect(screen.queryByText('Saved')).not.toBeInTheDocument()
  expect(sent).toEqual([change(set)])
})

// @scenario management-pages :: Approval on the page
test('the settings of the automatic approval cannot be changed', async () => {
  playSettings(common())
  await openSettings()
  expect(screen.getByText('Read-only. Only the server file changes it.')).toBeVisible()
  const table = screen.getByRole('table', { name: 'Automatic approval' })
  expect(within(table).getAllByRole('row').map((row) => within(row).queryAllByRole('cell').map((cell) => cell.textContent)))
    .toEqual([
      [],
      ['Largest number of changed lines', '500'],
      ['Approve pull requests of other authors', 'No'],
      ['Wait for the checks of GitHub', 'Yes'],
      ['Never approve changes in', 'Migrations, Dependencies, CI and deployment'],
    ])
  for (const role of ['textbox', 'switch', 'checkbox', 'combobox', 'button']) {
    expect(within(table).queryByRole(role)).not.toBeInTheDocument()
  }
})

test('an approval without a limit and without closed areas', async () => {
  playSettings(common({
    approve_max_changed_lines: setting(0, { read_only: true }), approve_block_sensitive: setting([], { read_only: true }),
  }))
  await openSettings()
  expect(screen.getByRole('row', { name: 'Largest number of changed lines No limit' })).toBeVisible()
  expect(screen.getByRole('row', { name: 'Never approve changes in —' })).toBeVisible()
})
