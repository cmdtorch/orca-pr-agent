import { screen, within } from '@testing-library/react'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import usual from '../../../../../auto-review/config.json'
import { playServer } from '../../test/play'
import { openPage, passTime, setClock } from '../../test/render'

const PAGES = [
  { address: '/guide', section: 'How it works', title: 'How the review bot works' },
  { address: '/guide/findings', section: 'Work with findings', title: 'Work with findings' },
  { address: '/guide/setup', section: 'Set up your repository', title: 'Set up your repository' },
  { address: '/guide/settings', section: 'Settings', title: 'Settings' },
  { address: '/guide/help', section: 'Something is wrong?', title: 'Something is wrong?' },
]

let lessMotion: boolean
const plays = vi.fn(() => Promise.resolve())

// jsdom plays no film and knows no device.
beforeEach(() => {
  lessMotion = false
  plays.mockClear()
  vi.spyOn(HTMLMediaElement.prototype, 'play').mockImplementation(plays)
  vi.stubGlobal('matchMedia', (query: string) => ({ matches: query.includes('reduced-motion') && lessMotion }))
})

afterEach(() => {
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

const film = () => screen.getByLabelText<HTMLVideoElement>(/^A film without sound/)
const title = () => screen.getByRole('heading', { level: 1 }).textContent
const file = () => document.querySelector('pre')?.textContent

// @scenario developer-guide :: Guide without a session
test.each(PAGES)('$address opens without a session and without a request', ({ address, section, title: name }) => {
  const requests = vi.spyOn(globalThis, 'fetch')
  openPage(address)
  expect(title()).toBe(name)
  expect(document.title).toBe(`${name} · PR-Agent guide`)
  expect(screen.getByRole('link', { current: 'page' })).toHaveTextContent(section)
  expect(film().getAttribute('src')).toMatch(/\.mp4$/)
  expect(requests).not.toHaveBeenCalled()
})

// @scenario developer-guide :: Way through the guide
test('the card at the end of each page opens the next section', async () => {
  const { user } = openPage('/guide')
  for (const { section, title: name } of PAGES.slice(1)) {
    await user.click(screen.getByRole('link', { name: new RegExp(`^Next\\s*${section.replace('?', '\\?')}$`) }))
    expect(title()).toBe(name)
  }
  expect(screen.queryByRole('link', { name: /^Next/ })).not.toBeInTheDocument()
  expect(screen.getByRole('link', { name: 'the full guide on GitHub' }))
    .toHaveAttribute('href', 'https://github.com/cmdtorch/orca-pr-agent/blob/main/docs/for-developers.md')
})

// @scenario developer-guide :: Open a section of the guide
test('the menu opens each section', async () => {
  const { user } = openPage('/guide/help')
  const menu = within(screen.getByRole('navigation', { name: 'Sections of the guide' }))
  for (const { address, section, title: name } of PAGES) {
    await user.click(menu.getByRole('link', { name: section }))
    expect(title()).toBe(name)
    expect(location.pathname).toBe(address)
  }
})

// @scenario developer-guide :: Unknown address of the guide
test('an unknown address opens the first page of the guide', () => {
  openPage('/guide/missing')
  expect(title()).toBe('How the review bot works')
  expect(location.pathname).toBe('/guide')
})

// @scenario developer-guide :: Guide stays apart from the sections
test('the pages of the team leads still need a session', async () => {
  playServer(null)
  openPage('/settings')
  expect(await screen.findByRole('heading', { name: 'Sign in' })).toBeVisible()
})

// @scenario developer-guide :: Film starts
test('the film starts by itself, without sound and with its controls', () => {
  openPage('/guide')
  expect(plays).toHaveBeenCalledOnce()
  expect(film().muted).toBe(true)
  expect(film().controls).toBe(true)
})

// @scenario developer-guide :: Device with less motion
test('the film waits on a device that asks for less motion', async () => {
  lessMotion = true
  const { user } = openPage('/guide')
  expect(plays).not.toHaveBeenCalled()
  await user.click(screen.getByRole('button', { name: 'A problem' }))
  expect(plays).toHaveBeenCalledOnce()
})

test('a browser that refuses to play breaks nothing', async () => {
  plays.mockImplementationOnce(() => Promise.reject(new DOMException('no', 'NotAllowedError')))
  openPage('/guide')
  await Promise.resolve()
  expect(title()).toBe('How the review bot works')
})

// @scenario developer-guide :: Chapter of a film
test.each([
  ['/guide', { 'It waits': 4.2, 'The bot reads': 8.4, 'A problem': 13, 'You take the fix': 17.4, 'No problems': 21.7, 'A person approves': 26 }],
  ['/guide/findings', { 'Take the fix': 3, 'Fix it yourself': 8.1, 'Answer it': 13.4 }],
  ['/guide/setup', { 'Install the App': 3, 'Add your rules': 6.8, 'See it work': 13 }],
  ['/guide/settings', { Language: 3, 'Quiet time': 7.8, 'Files to leave out': 13.7 }],
  ['/guide/help', { 'It is a draft': 3, 'It is late': 9.4, 'It failed': 15 }],
])('the chapters of the film of %s', async (address, chapters) => {
  const { user } = openPage(address)
  const buttons = within(screen.getByRole('group', { name: 'Chapters of the film' }))
  expect(buttons.getAllByRole('button')).toHaveLength(Object.keys(chapters).length)
  for (const [name, second] of Object.entries(chapters)) {
    plays.mockClear()
    await user.click(buttons.getByRole('button', { name }))
    expect(film().currentTime).toBe(second)
    expect(plays).toHaveBeenCalledOnce()
  }
})

// @scenario developer-guide :: Part of a finding
test('each part of the finding has its explanation', async () => {
  const { user } = openPage('/guide/findings')
  expect(screen.getByRole('heading', { name: 'How serious it is' })).toBeVisible()
  expect(screen.getByText('Lost data, a security hole, wrong money')).toBeVisible()
  for (const [part, explanation] of [
    [/^Page 1 shows orders/, 'What goes wrong, and when'],
    [/start = \(page - 1\)/, 'The fix, ready to use'],
    ['Commit suggestion', 'One click makes the commit'],
    [/^Major/, 'How serious it is'],
  ] as const) {
    const button = screen.getByRole('button', { name: part })
    await user.click(button)
    expect(screen.getByRole('heading', { name: explanation })).toBeVisible()
    expect(screen.getAllByRole('button', { pressed: true })).toEqual([button])
  }
})

// @scenario developer-guide :: Checklist
test('a task of the checklist can be marked', async () => {
  const { user } = openPage('/guide/setup')
  const [first, ...others] = screen.getAllByRole('checkbox')
  expect(others).toHaveLength(3)
  await user.click(first!)
  expect(first).toBeChecked()
  for (const other of others) expect(other).not.toBeChecked()
})

// @scenario developer-guide :: Copy of a file
test('the example of the rules is copied', async () => {
  setClock()
  const { user } = openPage('/guide/setup')
  await user.click(screen.getByRole('button', { name: 'Copy' }))
  expect(await screen.findByRole('button', { name: 'Copied' })).toBeVisible()
  expect(await navigator.clipboard.readText()).toBe(file())
  expect(file()).toMatch(/^# Rules of this project\n\n- Money is an integer number of cents/)
  await passTime(2)
  expect(screen.getByRole('button', { name: 'Copy' })).toBeVisible()
})

// @scenario developer-guide :: Copy is not possible
test('without a clipboard the page says to copy by hand', async () => {
  const { user } = openPage('/guide/setup')
  vi.spyOn(navigator.clipboard, 'writeText').mockRejectedValue(new Error('no'))
  await user.click(screen.getByRole('button', { name: 'Copy' }))
  expect(await screen.findByRole('button', { name: 'Select and copy' })).toBeVisible()
})

// @scenario developer-guide :: Usual settings need no file
test('without a choice there is no file', () => {
  openPage('/guide/settings')
  expect(screen.getByText('You use the usual settings. You need no file.')).toBeVisible()
  expect(file()).toBeUndefined()
  expect(screen.getByRole('button', { name: 'Copy' })).toBeDisabled()
  for (const field of screen.getAllByRole('combobox')) expect(field).toHaveDisplayValue('As usual')
})

// @scenario developer-guide :: File with the chosen settings
test('the file holds only the chosen settings, and the whole list of files', async () => {
  const { user } = openPage('/guide/settings')
  const settings = () => JSON.parse(file()!) as unknown
  await user.selectOptions(screen.getByLabelText('Language of the findings'), 'German')
  expect(settings()).toEqual({ language: 'German' })
  await user.selectOptions(screen.getByLabelText('Wait after the last commit'), '15 minutes')
  await user.selectOptions(screen.getByLabelText('Most findings in one review'), '20')
  await user.click(screen.getByLabelText('Review drafts too'))
  await user.click(screen.getByLabelText('Leave out src/generated/'))
  expect(settings()).toEqual({
    language: 'German', quiet_minutes: 15, max_findings: 20, skip_drafts: false,
    diff_ignore: [...usual.diff_ignore, 'src/generated/*'],
  })
  await user.click(screen.getByRole('button', { name: 'Copy' }))
  expect(await navigator.clipboard.readText()).toBe(file())
  await user.selectOptions(screen.getByLabelText('Language of the findings'), 'As usual')
  expect(settings()).not.toHaveProperty('language')
})

// @scenario developer-guide :: Team leads changed a usual value
test('a chosen value is in the file, also when the product starts with it', async () => {
  const { user } = openPage('/guide/settings')
  await user.selectOptions(screen.getByLabelText('Language of the findings'), usual.language)
  await user.selectOptions(screen.getByLabelText('Wait after the last commit'), String(usual.quiet_minutes))
  await user.selectOptions(screen.getByLabelText('Most findings in one review'), String(usual.max_findings))
  expect(JSON.parse(file()!)).toEqual({
    language: usual.language, quiet_minutes: usual.quiet_minutes, max_findings: usual.max_findings,
  })
})

// @scenario developer-guide :: Answer to a problem
test('each problem has one answer', async () => {
  const { user } = openPage('/guide/help')
  const answers = {
    'A comment about a delay': 'Do nothing',
    'Not ready': 'Fix or answer the findings',
    'Still red after my answer': 'Push a commit, or ask for a new review',
    'A person must approve': 'Look at it with extra care',
    'The review failed': 'Tell your team lead',
    'Nothing at all': 'See the list of skipped pull requests below',
    'The same wrong finding again': 'Write a rule in AGENTS.md',
    'Eyes for a long time': 'Wait, or ask your team lead',
  }
  expect(screen.getByRole('heading', { level: 3 })).toHaveTextContent('Wait, or ask your team lead')
  for (const [problem, answer] of Object.entries(answers)) {
    const button = screen.getByRole('button', { name: problem })
    await user.click(button)
    expect(screen.getByRole('heading', { level: 3 })).toHaveTextContent(answer)
    expect(screen.getAllByRole('button', { pressed: true })).toEqual([button])
  }
})

// @scenario developer-guide :: Theme of the guide
test('the button changes the theme, and the browser keeps it', async () => {
  const { user } = openPage('/guide')
  await user.click(screen.getByRole('button', { name: 'Change theme' }))
  expect(document.documentElement.dataset.theme).toBe('light')
  expect(localStorage.getItem('theme')).toBe('light')
})
