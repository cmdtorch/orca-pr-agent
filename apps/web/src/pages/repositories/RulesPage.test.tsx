import { screen, waitFor, within } from '@testing-library/react'
import { beforeEach, expect, test } from 'vitest'
import type { Settings } from '../../api/types'
import { setting, settings } from '../../test/answers'
import { NO_ANSWER, noAnswer, play, playServer, refuse } from '../../test/play'
import { openPage, setClock } from '../../test/render'

const PATH = '/repositories/acme/core-billing/settings'
const FINDINGS = '`max_findings` must be a whole number from 1 to 20'

/** Every rule with the default value, except the given ones. */
const rules = (fields: Settings['settings'] = {}) => settings({
  language: setting('English'),
  skip_drafts: setting(true),
  skip_titles: setting(['^\\[?wip\\b']),
  skip_base_branches: setting([]),
  skip_head_branches: setting([]),
  skip_authors: setting([]),
  skip_labels: setting(['no-review']),
  diff_ignore: setting(['*.lock', '*.snap']),
  context_files: setting(['AGENTS.md']),
  max_findings: setting(10),
  min_confidence: setting(7),
  quiet_minutes: setting(1),
  approve_others: setting(false, { read_only: true }),
  ...fields,
})
const own = (value: unknown) => setting(value, { source: 'team_repository', team_value: value })

beforeEach(() => {
  setClock()
  playServer()
})

/** The server has `before`, and after an accepted change `after`. The list has the requests for the change. */
function playRules(before: Settings, after = before) {
  let now = before
  play('get', PATH, () => now)
  return play('patch', PATH, () => {
    now = after
    return { team_values: {} }
  })
}

async function openRules() {
  const { user } = openPage('/repositories/acme/core-billing')
  await screen.findByRole('textbox', { name: 'Language' })
  return user
}

const field = (name: string) => screen.getByLabelText<HTMLInputElement>(name)
const row = (name: string) => within(field(name).closest<HTMLElement>('.setting')!)
const place = (name: string) => field(name).closest('.setting')!.querySelector('.badge')!.textContent
const saveButton = () => screen.getByRole('button', { name: 'Save changes' })
const change = (set: Record<string, unknown>) => ({ path: PATH, query: {}, body: { set } })

// @scenario management-pages :: Save rules
test('"Save changes" sends all changed rules in one request', async () => {
  const sent = playRules(
    rules({ language: setting('German', { source: 'server' }) }),
    rules({
      language: setting('German', { source: 'server' }),
      max_findings: own(5), skip_base_branches: own(['^legacy/']), skip_drafts: own(false),
    }),
  )
  const user = await openRules()
  const names = screen.getAllByText('Default').length
  await user.clear(field('Largest number of findings'))
  await user.type(field('Largest number of findings'), '5')
  await user.type(field('Skip base branches'), '^legacy/')
  await user.click(field('Skip drafts'))
  await user.click(saveButton())

  expect(await screen.findByText('Saved')).toBeVisible()
  await waitFor(() => expect(place('Largest number of findings')).toBe('This repository'))
  expect(place('Skip base branches')).toBe('This repository')
  expect(place('Skip drafts')).toBe('This repository')
  expect(field('Largest number of findings')).toHaveValue('5')
  expect(field('Skip base branches')).toHaveValue('^legacy/')
  expect(field('Skip drafts')).not.toBeChecked()
  expect(place('Language')).toBe('Server settings')
  expect(screen.getAllByText('Default')).toHaveLength(names - 3)
  expect(screen.getAllByText('This repository')).toHaveLength(3)
  expect(sent).toEqual([change({ max_findings: 5, skip_base_branches: ['^legacy/'], skip_drafts: false })])
  expect(saveButton()).toBeDisabled()
})

// @scenario management-pages :: Remove an own rule
test('"Remove" gives the common value back and keeps the other changed fields', async () => {
  const common = setting(8, { source: 'team_common' })
  const sent = playRules(rules({ min_confidence: own(5) }), rules({ min_confidence: common }))
  const user = await openRules()
  await user.type(field('Language'), ' UK')
  await user.type(field('Smallest confidence'), '0')
  await user.click(row('Smallest confidence').getByRole('button', { name: 'Remove' }))

  await waitFor(() => expect(place('Smallest confidence')).toBe('Common value'))
  expect(field('Smallest confidence')).toHaveValue('8')
  expect(row('Smallest confidence').queryByRole('button')).not.toBeInTheDocument()
  expect(sent).toEqual([{ path: PATH, query: {}, body: { remove: ['min_confidence'] } }])
  expect(field('Language')).toHaveValue('English UK')

  await user.click(saveButton())
  await waitFor(() => expect(sent).toHaveLength(2))
  expect(sent[1]).toEqual(change({ language: 'English UK' }))
})

// @scenario management-pages :: Names of the places
test('every rule names the place of its value', async () => {
  playRules(rules({
    max_findings: setting(10, { source: 'config' }),
    min_confidence: setting(8, { source: 'server' }),
    language: setting('German', { source: 'team_common' }),
    skip_authors: setting(['dependabot'], { source: 'repository_file' }),
    skip_drafts: own(false),
    quiet_minutes: setting(3, { source: 'server_repository' }),
  }))
  await openRules()
  expect(place('Largest number of findings')).toBe('Default')
  expect(place('Smallest confidence')).toBe('Server settings')
  expect(place('Language')).toBe('Common value')
  expect(place('Skip authors')).toBe('.pr-review.json')
  expect(place('Skip drafts')).toBe('This repository')
  expect(place('Quiet minutes')).toBe('Server settings')
  expect(screen.getAllByRole('button', { name: 'Remove' })).toHaveLength(1)
})

// @scenario management-pages :: Own rule is not in use
test('an own rule that the server settings overrule', async () => {
  playRules(rules({
    max_findings: setting(8, { source: 'server_repository', team_value: 5 }),
    skip_drafts: setting(true, { source: 'server_repository', team_value: false }),
    skip_labels: setting(['wip'], { source: 'server_repository', team_value: ['a', 'b'] }),
    skip_authors: setting(['bot'], { source: 'server_repository', team_value: [] }),
  }))
  await openRules()
  expect(field('Largest number of findings')).toHaveValue('8')
  expect(place('Largest number of findings')).toBe('Server settings')
  expect(row('Largest number of findings').getByText('Your value 5 is not in use')).toBeVisible()
  expect(row('Largest number of findings').getByRole('button', { name: 'Remove' })).toBeEnabled()
  expect(row('Skip drafts').getByText('Your value Off is not in use')).toBeVisible()
  expect(row('Skip labels').getByText('Your value a, b is not in use')).toBeVisible()
  expect(row('Skip authors').getByText('Your value None is not in use')).toBeVisible()
  expect(screen.getAllByText(/is not in use/)).toHaveLength(4)
})

// @scenario management-pages :: Wrong rule
test('a wrong rule keeps all entered values', async () => {
  playRules(rules())
  const sent = play('patch', PATH, refuse(422, FINDINGS, 'max_findings'))
  const user = await openRules()
  await user.clear(field('Largest number of findings'))
  await user.type(field('Largest number of findings'), '25')
  await user.clear(field('Language'))
  await user.type(field('Language'), 'German')
  await user.click(saveButton())

  expect(await row('Largest number of findings').findByText(FINDINGS)).toBeVisible()
  expect(field('Largest number of findings')).toBeInvalid()
  expect(field('Largest number of findings')).toHaveFocus()
  expect(field('Largest number of findings')).toHaveAccessibleDescription(`1 to 20 ${FINDINGS} Default`)
  expect(field('Largest number of findings')).toHaveValue('25')
  expect(field('Language')).toHaveValue('German')
  expect(field('Language')).toBeValid()
  expect(place('Language')).toBe('Default')
  expect(screen.queryByText('Saved')).not.toBeInTheDocument()
  expect(sent).toEqual([change({ max_findings: 25, language: 'German' })])

  await user.clear(field('Largest number of findings'))
  await user.type(field('Largest number of findings'), '10') // the saved value again
  expect(screen.queryByText(FINDINGS)).not.toBeInTheDocument()
})

// @scenario management-pages :: Empty number or language
test.each([
  ['Largest number of findings', '10', 'max_findings', null, FINDINGS],
  ['Language', 'English', 'language', '', '`language` must be a text of 1 to 50 characters'],
])('an empty field: %s', async (name, before, key, value, error) => {
  playRules(rules())
  const sent = play('patch', PATH, refuse(422, error, key))
  const user = await openRules()
  expect(field(name)).toHaveValue(before)
  await user.clear(field(name))
  await user.click(saveButton())
  expect(await row(name).findByText(error)).toBeVisible()
  expect(field(name)).toHaveValue('')
  expect(place(name)).toBe('Default')
  expect(screen.queryByText('Saved')).not.toBeInTheDocument()
  expect(sent).toEqual([change({ [key]: value })])
})

test.each(['many', '5.5', '1e1'])('a text that is no whole number goes as null: %s', async (text) => {
  playRules(rules())
  const sent = play('patch', PATH, refuse(422, FINDINGS, 'max_findings'))
  const user = await openRules()
  await user.clear(field('Largest number of findings'))
  await user.type(field('Largest number of findings'), text)
  await user.click(saveButton())
  expect(await screen.findByText(FINDINGS)).toBeVisible()
  expect(sent).toEqual([change({ max_findings: null })])
})

// @scenario management-pages :: Wrong expression on the page
test('a wrong expression', async () => {
  const error = '`skip_titles` holds a wrong regular expression: [: unterminated character set at position 0'
  playRules(rules())
  const sent = play('patch', PATH, refuse(422, error, 'skip_titles'))
  const user = await openRules()
  await user.clear(field('Skip titles'))
  await user.type(field('Skip titles'), '[[') // "[[" types one "["
  await user.click(saveButton())
  const text = await row('Skip titles').findByText(error)
  expect(text.textContent).toMatch(/^`skip_titles` holds a wrong regular expression: \[/)
  expect(field('Skip titles')).toHaveValue('[')
  expect(place('Skip titles')).toBe('Default')
  expect(screen.queryByText('Saved')).not.toBeInTheDocument()
  expect(sent).toEqual([change({ skip_titles: ['['] })])
})

// @scenario management-pages :: List in a rule
test('a list has one entry on each line', async () => {
  const sent = playRules(rules(), rules({ skip_titles: own(['^a{1,2}$', '^b$']) }))
  const user = await openRules()
  await user.clear(field('Skip titles'))
  await user.click(field('Skip titles'))
  await user.paste('^a{1,2}$\n\n^b$')
  await user.click(saveButton())
  await waitFor(() => expect(place('Skip titles')).toBe('This repository'))
  expect(field('Skip titles')).toHaveValue('^a{1,2}$\n^b$')
  expect(sent).toEqual([change({ skip_titles: ['^a{1,2}$', '^b$'] })])
})

test('spaces around a login go away, and the ones of an expression stay', async () => {
  const sent = playRules(rules())
  const user = await openRules()
  await user.type(field('Skip authors'), ' dependabot ')
  await user.type(field('Skip base branches'), 'a ')
  await user.click(saveButton())
  await waitFor(() => expect(sent).toEqual([change({ skip_authors: ['dependabot'], skip_base_branches: ['a '] })]))
})

// @scenario management-pages :: Nothing was changed
test('without a change nothing can be saved', async () => {
  const sent = playRules(rules())
  const user = await openRules()
  expect(saveButton()).toBeDisabled()
  await user.type(field('Largest number of findings'), '0')
  expect(saveButton()).toBeEnabled()
  await user.type(field('Largest number of findings'), '{Backspace}')
  expect(saveButton()).toBeDisabled()
  await user.click(field('Skip drafts'))
  expect(saveButton()).toBeEnabled()
  await user.click(field('Skip drafts'))
  expect(saveButton()).toBeDisabled()
  await user.type(field('Skip titles'), '{Enter}') // an empty line is no entry
  expect(field('Skip titles')).toHaveValue('^\\[?wip\\b\n')
  expect(saveButton()).toBeDisabled()
  await user.type(field('Language'), '{Enter}')
  expect(sent).toEqual([])
})

// @scenario management-pages :: Rules of a repository that does not exist
test('the rules of a repository that does not exist', async () => {
  play('get', '/repositories/acme/nothing/settings', refuse(404, 'The repository does not exist'))
  const { user } = openPage('/repositories/acme/nothing')
  expect(await screen.findByRole('heading', { name: 'The repository does not exist' })).toBeVisible()
  expect(screen.queryByRole('button', { name: 'Save changes' })).not.toBeInTheDocument()
  await user.click(screen.getByRole('link', { name: 'Go to the repositories' }))
  expect(await screen.findByRole('heading', { level: 1, name: 'Repositories' })).toBeVisible()
  expect(window.location.pathname).toBe('/repositories')
})

test('a change without an answer keeps the values and can be sent again', async () => {
  playRules(rules())
  play('patch', PATH, noAnswer)
  const user = await openRules()
  await user.type(field('Language'), ' UK')
  await user.click(saveButton())
  expect(await screen.findByRole('alert')).toHaveTextContent(NO_ANSWER)
  expect(field('Language')).toHaveValue('English UK')
  await waitFor(() => expect(saveButton()).toBeEnabled())
})

test('the entered values stay on the page until the new ones are here', async () => {
  let answer: (settings: Settings) => void = () => {}
  const sent = playRules(rules())
  const user = await openRules()
  await user.type(field('Largest number of findings'), '{Backspace}')
  play('get', PATH, new Promise((resolve) => { answer = resolve }))
  await user.click(saveButton())
  expect(await screen.findByText('Saved')).toBeVisible()
  expect(field('Largest number of findings')).toHaveValue('1')
  expect(saveButton()).toBeDisabled()
  await user.type(field('Language'), ' UK') // a change during this time is not lost
  answer(rules({ max_findings: own(1) }))
  await waitFor(() => expect(place('Largest number of findings')).toBe('This repository'))
  expect(field('Language')).toHaveValue('English UK')
  await waitFor(() => expect(saveButton()).toBeEnabled())
  await user.click(saveButton())
  await waitFor(() => expect(sent).toHaveLength(2))
  expect(sent[1]).toEqual(change({ language: 'English UK' }))
})
