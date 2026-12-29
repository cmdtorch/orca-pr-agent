import { screen } from '@testing-library/react'
import { expect, test } from 'vitest'
import { page } from 'vitest/browser'
import { show } from '../test/render'
import { Button } from './button'
import { Card } from './section'
import './styles.css'
import { Table } from './table'

const long = 'a-name-without-a-place-for-a-break-'.repeat(6)

test('a row of a table is a block with the name of each value on a phone', async () => {
  await page.viewport(390, 844)
  show(
    <Card flush title="Waiting">
      <Table label="Waiting" rows={[{ id: 1 }]} rowKey={(row) => row.id} columns={[
        { title: 'Pull request', cell: () => long },
        { title: 'Attempts', number: true, cell: () => '0 of 3' },
        { title: '', cell: () => <><Button>Move to front</Button><Button tone="danger">Cancel</Button></> },
      ]} />
    </Card>,
  )
  const [name, attempts, actions] = screen.getAllByRole('cell')
  expect(getComputedStyle(name!, '::before').content).toBe('"Pull request"')
  expect(getComputedStyle(attempts!, '::before').content).toBe('"Attempts"')
  expect(attempts!.getBoundingClientRect().top).toBeGreaterThanOrEqual(name!.getBoundingClientRect().bottom)
  expect(actions!.getBoundingClientRect().top).toBeGreaterThanOrEqual(attempts!.getBoundingClientRect().bottom)
  expect(getComputedStyle(attempts!).textAlign).toBe('left')
  for (const button of screen.getAllByRole('button')) {
    expect(button).toBeVisible()
    expect(button.getBoundingClientRect().right).toBeLessThanOrEqual(390)
  }
  expect(document.documentElement.scrollWidth).toBe(390)
})
