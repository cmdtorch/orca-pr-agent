import { screen, waitFor } from '@testing-library/react'
import { expect, test } from 'vitest'
import { page } from 'vitest/browser'
import { openPage } from '../../test/render'
import '../../ui/styles.css'

const ADDRESSES = ['/guide', '/guide/findings', '/guide/setup', '/guide/settings', '/guide/help']

// @scenario developer-guide :: Guide on a phone
test.each(ADDRESSES.flatMap((address) => [390, 900, 1280].map((width) => [address, width] as const)))(
  '%s fits into %i pixels', async (address, width) => {
    await page.viewport(width, 844)
    openPage(address)
    expect(document.documentElement.scrollWidth).toBe(width)
    for (const element of document.querySelectorAll('main *')) {
      expect(element.getBoundingClientRect().right, element.outerHTML.slice(0, 80)).toBeLessThanOrEqual(width)
    }
  })

// The server of the tests gives out only whole files, so a film cannot jump here. `test_web_files.py` checks the server.
test.each([['/guide', 26], ['/guide/findings', 13.4], ['/guide/setup', 13], ['/guide/settings', 13.7], ['/guide/help', 15]])(
  'the browser can show the film of %s, and its last chapter is in it', async (address, last) => {
    openPage(address)
    const film = screen.getByLabelText<HTMLVideoElement>(/^A film without sound/)
    await waitFor(() => expect(film.readyState).toBeGreaterThanOrEqual(HTMLMediaElement.HAVE_METADATA), { timeout: 10_000 })
    expect([film.videoWidth, film.videoHeight]).toEqual([1920, 1080])
    expect(film.duration).toBeGreaterThan(last + 5)
  })
