# Test commands

- One file: `uv run pytest <file>`
- Full suite: `uv run pytest`

The commands above are for the Python tests. One test file of the web interface (`*.test.ts` and `*.test.tsx` in
`apps/web`) runs with `npm --prefix apps/web test -- <file>`, where the path is relative to `apps/web`, for example
`npm --prefix apps/web test -- src/app/shell.test.tsx`.
