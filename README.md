# PR review bot

Reviews the pull requests of every repository a GitHub App is installed on. Claude Code only reads the code. Only the
script `auto-review/prbot.py` writes to GitHub: one review with line comments and suggestions, and a commit status.

It needs no server of its own kind: a timer starts the script, a small web page shows the statistics.

## What is here

| Path | What it is |
|---|---|
| `auto-review/prbot.py` | The reviewer |
| `auto-review/config.json` | Common settings |
| `auto-review/config.local.example.json` | Template of the settings of one server: the App and the paths |
| `auto-review/INSTRUCTIONS.md`, `RE-REVIEW.md`, `CHECKLIST.md` | Review rules, the same for every project |
| `auto-review/projects/EXAMPLE.md` | Template of extra review rules of one project (optional) |
| `dashboard/` | The web page with statistics: `server.py` and `index.html` |
| `deploy/` | systemd units: the timer and the dashboard |
| `tests/` | Tests of the reviewer |

Not in git: `auto-review/data/` (state, clones, logs, the database), `auto-review/config.local.json`,
`auto-review/projects/<owner>__<name>.md` and the App's private key.

## What a server needs

- `python3` (3.10 or newer, with `sqlite3`), `git`, `gh`, `openssl`.
- Claude Code (`claude`), signed in. `claude setup-token` makes a long-lived sign-in for a server.
- The private key of the GitHub App, in a file that only the bot's user can read (mode 600).

The GitHub App needs these repository permissions: Contents read, Metadata read, Pull requests read and write,
Commit statuses read and write. Checks read is needed for a private repository with `approve_needs_ci`.

## Install

1. Clone this repository to `~/orca-pr-agent`.
2. Copy `auto-review/config.local.example.json` to `auto-review/config.local.json`.
3. Put the App ID, the path of the key and the Claude configuration folder into it.
4. Run `python3 auto-review/prbot.py status`. It must print the settings with no error.
5. Install the timer and the dashboard:

   ```
   mkdir -p ~/.config/systemd/user
   cp deploy/*.service deploy/*.timer ~/.config/systemd/user/
   systemctl --user daemon-reload
   systemctl --user enable --now pr-review-bot.timer pr-review-dashboard.service
   loginctl enable-linger "$USER"
   ```

   The units expect the repository in `~/orca-pr-agent`. Change `ExecStart` for another folder.

## Add a repository

Install the GitHub App on the repository. That is all: the next run of the timer finds it.

- In a repository found this way, the reviewer looks only at pull requests opened after it was found.
  `prbot.py review <owner/name> <number>`, or "Review now" in the dashboard, reviews an older one.
- `skip_repos` in the settings lists repositories to leave alone (`*` matches any text).
- `"discover": false` turns this off. Then the reviewer works on the repositories under `repos` in `config.local.json`.

## Rules of a project

The reviewer reads `AGENTS.md` and `CLAUDE.md` from the default branch of the reviewed repository and uses them as the
project's rules. A pull request cannot change the rules of its own review. `context_files` in the settings names other
files; `context_max_lines` (500) limits their size.

`auto-review/projects/<owner>__<name>.md` is optional: rules that the project's own files do not have.

## Settings

Later ones win:

1. `auto-review/config.json`: common settings.
2. `auto-review/config.local.json`: this server.
3. The table `settings` of the database: what the dashboard changes while the bot runs, e.g. `max_parallel`. Only
   a fixed list of settings is accepted; approval, the App and paths are not in it.
4. `.pr-review.json` on the default branch of a reviewed repository: what its team sets for itself. Only `language`,
   `skip_drafts`, `skip_titles`, `skip_base_branches`, `skip_head_branches`, `skip_authors`, `skip_labels`,
   `diff_ignore`, `context_files`, `max_findings`, `min_confidence` and `quiet_minutes` are accepted. The file is read
   again every 15 minutes.
5. `repos` in `config.local.json`: what the server says about one repository.

`max_parallel` (2) is the number of reviews that run at one time, over all repositories.

## Dashboard

`dashboard/server.py` serves a page with statistics, open pull requests, the last reviews, the log and a few settings.
It reads the database and writes only its table `settings`. "Review now" starts `prbot.py review`.

It listens on `127.0.0.1:8765`. `dashboard` in `config.local.json` changes that:
`{"host": "0.0.0.0", "port": 8765, "password": "..."}`. A password is required for any host but `127.0.0.1`. Put it
behind HTTPS when it is open to the internet, or reach it through an SSH tunnel:
`ssh -N -L 8765:127.0.0.1:8765 <server>`.

## Statistics

`auto-review/data/bot.db` is a SQLite database: `reviews`, `findings`, `prs` (opened, merged, closed), `log` and
`settings`. The reviews do not need it: when it has a problem, they go on, and `history.jsonl` keeps each published
review.

## Update

Run `git pull`. The next review uses the new files. Restart the dashboard after a change in `dashboard/`:
`systemctl --user restart pr-review-dashboard`.

## Tests

The tests need only `python3` and `git`. They use a copy of the bot in a temporary folder, a stub GitHub and a stub
reviewer. Run them from the root of this repository:

```
python3 -m unittest tests/test_repository_settings.py  # one file
python3 -m unittest discover -s tests -t .            # all tests
```

## Commands

```
prbot.py status                        settings, last reviews, end of the log
prbot.py review <owner/name> <number>  review one pull request now
prbot.py cycle                         what the timer runs every 5 minutes
```

`tick` and `report` are the two halves of `cycle`, for a caller that wants the list of new reviews as JSON lines.
