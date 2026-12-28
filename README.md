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
| `auto-review/config.local.example.json` | Template of the settings of one server: the App, the paths, and `repos`: the repositories, each with what it does differently |
| `auto-review/INSTRUCTIONS.md`, `RE-REVIEW.md` | Review rules, the same for every project |
| `auto-review/projects/EXAMPLE.md` | Template of the review rules of one project |

Not in git: `auto-review/data/` (state, clones, logs, `history.jsonl`), `auto-review/config.local.json`, the project
rules `auto-review/projects/<owner>__<name>.md`, the App's
private key, and the files Orca writes (`AGENTS.md`, `CLAUDE.md`, `MEMORY.md`, `memory/`, `bot.json`).

## What a server needs

- Orca, with the Claude CLI signed in.
- `python3` (3.10 or newer), `git`, `gh`, `openssl`.
- The private key of the GitHub App, in a file that only the bot's user can read (mode 600).

The GitHub App needs these repository permissions: Contents read, Metadata read, Pull requests read and write,
Commit statuses read and write. Checks read is needed for a private repository with `approve_needs_ci`.

## Install on a new server

1. Create an empty bot in Orca.
2. Clone this repository into the bot's folder, `~/.orca/bots/<bot>/`. Keep the files Orca wrote there.
3. Copy `auto-review/config.local.example.json` to `auto-review/config.local.json`.
4. Put the App ID, the path of the key, the Claude configuration folder and the repositories into `config.local.json`.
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

1. Install the GitHub App on the repository.
2. Add `"owner/name": {}` under `repos` in `auto-review/config.local.json`. Put settings that differ into the braces.
3. Optional: copy `auto-review/projects/EXAMPLE.md` to `auto-review/projects/owner__name.md` and fill it in.
4. Set `review_prs_after` for it to the number of the newest pull request when the open ones must be skipped.

## Update

Run `git pull` in the bot's folder. The next review uses the new files. Nothing restarts.

## Commands

```
prbot.py status                        settings, last reviews, end of the log
prbot.py review <owner/name> <number>  review one pull request now
prbot.py tick                          what the automation runs every 5 minutes
prbot.py report                        reviews not reported yet, as JSON lines
```
