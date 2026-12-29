# Web interface

The pages for the team leads: React, TypeScript and Vite. The build makes ready files, and the server in `apps/api/`
gives them out. All data and actions come from its API under `/api/v1`.

You need Node.js 22 (22.22.2 or newer) with npm. Run all commands from the root of the repository. First install the
packages into `apps/web/node_modules/`:

```
npm --prefix apps/web ci
```

## Development server

Start the product and the development server, each in its own terminal:

```
DEV_PASSWORD=<at least 12 characters> uv run python apps/api/dev.py --account anna
npm --prefix apps/web run dev
```

Open http://127.0.0.1:5173. A change of the code shows at once. The development server passes `/api/` on to
http://127.0.0.1:8000. `API_SERVER=http://127.0.0.1:<port>` in its environment names another port of `dev.py`.

The product accepts a change only from its own address. So the development server puts this address into the header
`Origin` of its own pages. It does this only for development: the build does not hold it.

## Parts for the pages

A page is one component at a fixed path, for example `src/pages/queue/QueuePage.tsx`. `src/app/App.tsx` has the
addresses. A page keeps its own rules in a CSS file of its own folder, with class names that begin with the page.

`src/api/`:

| File | What it has |
|---|---|
| `schema.ts` | The types of the API, generated. After a change of a route: `uv run python apps/api/tests/test_api_types.py` |
| `types.ts` | Short names for them: `Status`, `QueueEntry`, `Review` |
| `queries.ts` | One query for each GET: `useQuery(queueQuery())`. `keys` names the data that an action changes |
| `actions.ts` | One function for each change: `cancelReview(id)` |
| `client.ts` | `ApiError` with `message` (the text for the team lead), `status` and `field` |

`src/ui/`:

| File | What it has |
|---|---|
| `section.tsx` | `PageHead`, `BackLink`, `Card`, `SectionState` with `Empty` and the placeholders, `Notice` |
| `table.tsx`, `pager.tsx` | `Table` in a `<Card flush>`: blocks in a narrow place. `Pager` |
| `filters.ts` | `useFilters(names)`: filters and page in the address. Give `asked` to the query |
| `fields.tsx` | Fields with label, hint and error; `RepositoryFilter`, `AuthorFilter`, `CheckField`, `Switch`, `ChoiceBar` |
| `button.tsx` | `Button`, `ActionButton` (sends one request), `IconButton`, `LinkButton`, `ExternalButton` |
| `action.ts`, `form.ts` | `useAction` for one request, `useForm` for a request with fields |
| `dialog.tsx` | `ConfirmDialog` asks before an action, `FormDialog` has fields. Show them with `{isOpen && <... />}` |
| `messages.tsx` | `useMessages().show('Saved')` |
| `chart.tsx` | `Bar`, and `ColumnChart`: columns for days or weeks, which scroll inside of the chart. The numbers are texts |
| `badge.tsx`, `icon.tsx`, `pull-request.tsx`, `limit.tsx` | Badges, icons, the name of a pull request, `LimitNotice` |
| `format.ts`, `now.ts` | Times in UTC, durations, tokens, percentages. `useNow()` gives the time of the server |
| `styles.css` | Colours, fonts and the common classes: `.stack`, `.row`, `.between`, `.grid-4`, `.filters`, `.muted`, `.mono` |

`src/app/session.ts` has `useLogin()`, the login of the signed-in team lead.

Set a size that comes from data with `style={{ width }}`. React sets it through the DOM, which the policy below allows.

## Tests

```
npm --prefix apps/web test -- src/app/shell.test.tsx  # one file, with a path relative to apps/web
npm --prefix apps/web test                          # all tests
```

- Files `*.browser.test.tsx` run in Chromium, all other tests in jsdom. Use Chromium for what needs a real layout, for
  example the width of a phone: `await page.viewport(390, 844)` with `page` from `vitest/browser`.
- MSW plays the server. A request without an answer fails, so no test reaches a real server.
- `src/test/render.tsx`: `openPage('/queue')` opens the whole interface at an address, `show(<Part />)` only a part.
  `setClock()` stops the clock at 29 December 2026, 12:04 UTC, and `passTime(5)` moves it on by 5 seconds.
- `src/test/play.ts`: `playServer()` signs in `anna` and answers every GET. `play('get', '/queue', [queueEntry()])` sets
  one answer and returns the list of the requests. `refuse(409, 'text')`, `noAnswer` and `wait` are other answers.
- `src/test/answers.ts` gives complete answers: `queueEntry({ number: 7 })`.
- A test in Chromium that needs the layout imports `src/ui/styles.css`.
- `src/app/phone.browser.test.tsx` opens every page at 390 pixels, with the long texts of `src/test/long-answers.ts`. Add
  a new page, dialog or field there.
- `vitest.config.ts` has the time limit of a test for all files.
- The types let `toHaveTextContent` take only a text. For a pattern use `expect(element.textContent).toMatch(/.../)`.
- Chromium must have the build that the package `playwright` names. This installs it into the cache of the user:
  `npm --prefix apps/web exec -- playwright install chromium`. A new version of `playwright` needs another build.

## Check and build

```
npm --prefix apps/web run check  # types, linter and build
npm --prefix apps/web run build  # only the build, into apps/web/dist/
```

The server gives out `index.html` and the files of `assets/`, and nothing else of the build. `dev.py` uses the folder
too, so the built pages are at http://127.0.0.1:8000. `WEB_FILES` in the environment of the server names another folder.

The server sends `Content-Security-Policy: default-src 'self'`. So the pages can load nothing from another site, and
`index.html` can hold no script or style of its own. `src/app/first-theme.js` sets the saved theme before the first
paint: the build puts it into the page as a file.
