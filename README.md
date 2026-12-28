# PR review bot

An Orca bot that reviews the pull requests of several GitHub repositories. It writes on GitHub as a GitHub App.
Claude only reads the code. Only the script `auto-review/prbot.py` writes to GitHub.

## What is here

| Path | What it is |
|---|---|
| `SOUL.md` | Who the Orca bot is and how it works |
| `.claude/skills/pr-review-checklist/` | The review checklist |
| `auto-review/prbot.py` | The reviewer. `prbot.py status` shows its state |
| `auto-review/config.json` | Settings of every repository |
| `auto-review/config.local.example.json` | Template of the settings of one server: the App, the paths, and `repos`: what one repository does differently |
| `auto-review/INSTRUCTIONS.md`, `RE-REVIEW.md` | Review rules, the same for every project |
| `auto-review/projects/EXAMPLE.md` | Template of the review rules of one project |
| `dashboard/` | The web page with statistics: `server.py` and `index.html` |

Not in git: `auto-review/data/` (state, clones, logs, `history.jsonl`), `auto-review/config.local.json`, the project
rules `auto-review/projects/<owner>__<name>.md`, the App's
private key, and the files Orca writes (`AGENTS.md`, `CLAUDE.md`, `MEMORY.md`, `memory/`, `bot.json`).

## What a server needs

- Orca, with the Claude CLI signed in.
- `python3` (3.10 or newer, with `sqlite3`), `git`, `gh`, `openssl`.
- The private key of the GitHub App, in a file that only the bot's user can read (mode 600).

The GitHub App needs these repository permissions: Contents read, Metadata read, Pull requests read and write,
Commit statuses read and write. Checks read is needed for a private repository with `approve_needs_ci`.

## Install on a new server

1. Create an empty bot in Orca.
2. Clone this repository into the bot's folder, `~/.orca/bots/<bot>/`. Keep the files Orca wrote there.
3. Copy `auto-review/config.local.example.json` to `auto-review/config.local.json`.
4. Put the App ID, the path of the key, and the Claude configuration folder into `config.local.json`.
5. Change the path of `prbot.py` in `SOUL.md` when the bot's folder has another name.
6. Run `python3 auto-review/prbot.py status`. It must print the settings with no error.
7. Create the automation:

   ```
   orca automations create --bot "<bot>" --name "PR auto-review" --schedule "*/5 * * * *" \
     --precheck "/usr/bin/python3 <bot folder>/auto-review/prbot.py tick" \
     --prompt "Read SOUL.md. Run \`/usr/bin/python3 <bot folder>/auto-review/prbot.py report\` once. Write one line per pull request: repository, number, count of findings, link. If it says there is nothing new, answer in one line. Do nothing else."
   ```

   Check the option names with `orca automations create --help`.

## Rules of a project

The reviewer reads `AGENTS.md` and `CLAUDE.md` from the default branch of the reviewed repository and uses them as the
project's rules. A pull request cannot change the rules of its own review. `context_files` in the settings names other
files; `context_max_lines` (500) limits their size.

`auto-review/projects/<owner>__<name>.md` is optional: rules that the project's own files do not have.

## Add a repository

Install the GitHub App on the repository. That is all: the next `tick` finds it.

- In a repository found this way, the reviewer looks only at pull requests opened after it was found.
  `prbot.py review <owner/name> <number>` reviews an older one.
- `skip_repos` in the settings lists repositories to leave alone (`*` matches any text).
- `"discover": false` turns this off. Then the reviewer works on the repositories under `repos` in `config.local.json`.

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
5. `repos` in `config.local.json`: what the server says about one repository, e.g. `ticket_prefixes`.

`max_parallel` (2) is the number of reviews that run at one time, over all repositories.

## Statistics

`auto-review/data/bot.db` is a SQLite database for the dashboard: `reviews`, `findings`, `prs` (opened, merged, closed),
`log` and `settings`. The reviews do not need it: when it has a problem, they go on, and `history.jsonl` keeps each
published review.

## Dashboard

`python3 dashboard/server.py` starts a web page with statistics, open pull requests, the last reviews, the log and a
few settings. It reads the database and writes only its table `settings`. It does not talk to GitHub and does not see
the App's key.

It listens on `127.0.0.1:8765`. `dashboard` in `config.local.json` changes that:
`{"host": "0.0.0.0", "port": 8765, "password": "..."}`. A password is required for any host but `127.0.0.1`. Put it
behind HTTPS when it is open to the internet.

## Update

Run `git pull` in the bot's folder. The next review uses the new files. Nothing restarts.

## Commands

```
prbot.py status                        settings, last reviews, end of the log
prbot.py review <owner/name> <number>  review one pull request now
prbot.py tick                          what the automation runs every 5 minutes
prbot.py report                        reviews not reported yet, as JSON lines
```
