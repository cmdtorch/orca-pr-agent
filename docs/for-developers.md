# The review bot: a guide for developers

This guide is for teams whose repository the bot reviews. The bot reads each pull request, writes its findings as a
review on GitHub and sets the status `pr-review`. You need no account and no new tool: you work with it on GitHub.
The server of the bot shows a shorter guide with films at the address `/guide`.

- [Prepare your repository](#prepare-your-repository): once, by one person of the team
- [What happens to a pull request](#what-happens-to-a-pull-request)
- [How to work with the findings](#how-to-work-with-the-findings)
- [When something is not as expected](#when-something-is-not-as-expected)
- [Settings of the repository](#settings-of-the-repository)
- [What the bot does with your code](#what-the-bot-does-with-your-code)

A **team lead** in this guide is a person with an account in the web interface of the bot.

## Prepare your repository

Only step 1 is necessary. Step 2 improves the reviews most.

1. **Install the GitHub App of the bot on the repository.** An owner of the repository or of the organization does it.
   Ask a team lead for the link. From then on the bot reviews each new pull request. It leaves the older ones alone.
2. **Write the rules of your project** in `AGENTS.md` or `CLAUDE.md` in the root of the default branch. See
   [below](#rules-of-the-project).
3. **Change the settings if you need to**, for example the language. Add `.pr-review.json` to the default branch. See
   [below](#settings-of-the-repository).
4. **Decide whether `pr-review` is a required check.** See [below](#a-required-check).
5. **Open a small pull request as a test.** The bot must react to it within about a minute.

### Rules of the project

Without rules the bot finds general errors: bugs, security holes, lost data, missing tests. With rules it also finds
code that breaks an agreement of your team. Write what a new colleague cannot see in the code:

```markdown
# Rules of this project

- Money is an integer number of cents. Never use float for it.
- Each endpoint under `/api/` checks the permission with `require_role`.
- Each migration can be reverted.
- A text for users comes from `locales/`, not from the code.
- `legacy/` gets only bug fixes. Do not report its old style.
```

- Write rules that a reader can check in the code. "Write clean code" does not help.
- The bot reads `AGENTS.md` first and then `CLAUDE.md`, together at most 500 lines. It does not see the rest, so put
  the important rules first.
- The bot does not follow links or imports such as `@docs/rules.md`. Put the rules into the file, or name the other
  file in `context_files`.
- Only the default branch counts. A pull request cannot change the rules of its own review.

### A required check

A branch rule of GitHub can demand the status `pr-review` before a merge. GitHub offers the name after the first
review. Know this before you turn it on:

- **One minor finding is enough for a red status.** You must fix it, or answer it and get a new review.
- **A skipped pull request gets no status, so GitHub blocks its merge.** This concerns pull requests of bots such as
  Dependabot, and those with the label `no-review`. A team lead can request a review of them.
- When the bot does not work, nobody can merge without an exception from the rule.

We recommend some weeks without the required check first.

## What happens to a pull request

1. You open a pull request that is not a draft. The bot puts it into its queue.
2. The bot shows on the pull request what it does:

   | You see | Meaning |
   |:--|:--|
   | 👀 | The review waits in the queue |
   | 🚀 | The review runs |
   | A comment with ⏳ | The limit of the model is used up. The review starts later by itself |
   | No reaction | The review ended, or the bot skips this pull request |

3. The bot publishes one review: a summary, a table with the risk, the findings on their lines, and a verdict.
4. The bot sets the status `pr-review` on the commit:

   | Status | Meaning |
   |:--|:--|
   | 🟡 Review in progress | Wait |
   | 🟢 No problems found | The bot found nothing to fix |
   | 🟢 No problems found; a person must approve | The same, but look with care: the change is large, touches migrations, dependencies or CI, or another check did not pass |
   | 🔴 Not ready: 1 critical, 2 minor | There are findings, or an earlier one is still open |
   | 🔴 Not ready: see the review | The verdict at the end of the review says why |
   | ❌ The review failed | Three attempts failed. Tell a team lead |
   | ❌ The review was cancelled | A new commit starts a new review |

The bot runs one review of a repository at a time. The others wait.

**The bot does not replace a colleague.** It can miss an error, and it can be wrong. With the usual settings it never
approves a pull request, and it never merges one.

### Pull requests that the bot skips

- Drafts. Mark the pull request as ready, and the review starts.
- A title that starts with `WIP` or `[WIP]`.
- The label `no-review`.
- Pull requests of bot accounts.
- Pull requests that are older than the installation of the App.

A team lead can request a review of each of them.

### What helps the bot

- **Say in the description what the change does and why.** The bot reads the title and the description.
- **Keep pull requests small.**
- **Start as a draft** while you still push often.
- **Name things that look wrong but are intended**, in the description or in a comment in the code.

## How to work with the findings

| Severity | Meaning |
|:--|:--|
| Critical | Lost data, a security hole, wrong money, or a break for most users |
| Major | Wrong behaviour in a real case, a broken screen or API, or a broken team rule with a real effect |
| Minor | A small real problem. The merge is safe |

Findings under **Not confirmed, please check** are less certain. They make the status red too.

For each finding do one of these:

- **Fix it.** Push a commit. When the finding has a button **Commit suggestion**, one click makes the fix. For several
  fixes in one commit, open "Files changed" and use **Add suggestion to batch**.
- **Answer it** when the bot is wrong or the behaviour is intended. Reply to the comment and give the reason, for
  example "`id` comes from our own table, users cannot set it". A closed discussion without a reason is enough only
  for a minor finding.

**The bot does not react to a comment at once.** It reads all replies at its next review. That review starts after a
new commit. If you only answered and have nothing to push, ask a team lead to request a review.

### The next review

A new commit starts a new review when no other commit came for 1 minute. The new review does not repeat everything. It
says for each earlier finding:

- **Fixed**: the problem is gone.
- **Answered**: your reason is good.
- **Still open**: the problem is there. The status stays red.

Then it lists only new problems. A merge of the base branch alone starts no new review: the commit gets the earlier
verdict.

## When something is not as expected

| Problem | What to do |
|:--|:--|
| No reaction after some minutes | See whether the bot [skips](#pull-requests-that-the-bot-skips) the pull request. A missed event is found within 15 minutes. After that tell a team lead |
| 👀 stays for a long time | Other reviews run first. A team lead can move yours to the front |
| A comment with ⏳ | Do nothing. The comment says when the review goes on, if the time is known |
| "The review failed" | Tell a team lead, who sees the error and can repeat the review. A new commit also starts a new one |
| The status is red after your answer | The bot has not read the answer yet. Push a commit, or ask a team lead for a review |
| The same wrong finding comes in many pull requests | Add a rule to `AGENTS.md` that says what is intended |
| The bot does not know a rule | See whether the rule is on the default branch and in the first 500 lines |
| A setting has no effect | The bot reads `.pr-review.json` every 15 minutes. A team lead can have set another value, which is stronger |

## Settings of the repository

The file `.pr-review.json` in the root of the default branch is optional. Write only what you want to change:

```json
{
  "language": "Russian",
  "quiet_minutes": 5,
  "skip_base_branches": ["^release/"],
  "diff_ignore": ["*.lock", "package-lock.json", "*.snap", "src/generated/*"]
}
```

**A list replaces the usual list and does not add to it.** Copy the usual values that you want to keep.

| Setting | Meaning | Usual value |
|:--|:--|:--|
| `language` | Language of the findings. The fixed words, such as "Verdict", stay English | `"English"` |
| `quiet_minutes` | Minutes without a new commit before a repeated review, 0 to 120 | `1` |
| `max_findings` | Most findings in one review, 1 to 20 | `10` |
| `min_confidence` | A finding below this value goes under "Not confirmed", 0 to 10 | `7` |
| `skip_drafts` | Skip drafts | `true` |
| `skip_titles` | Skip these titles (regular expressions) | `["^\\[?wip\\b"]` |
| `skip_base_branches` | Skip pull requests into these branches (regular expressions) | `[]` |
| `skip_head_branches` | Skip pull requests from these branches (regular expressions) | `[]` |
| `skip_labels` | Skip these labels (exact names) | `["no-review"]` |
| `skip_authors` | Skip these GitHub logins (exact names) | `[]` |
| `diff_ignore` | Files to leave out of the diff, such as generated ones. `*` also matches `/` | `["*.lock", "package-lock.json", "pnpm-lock.yaml", "*.min.js", "*.min.css", "*.map", "*.snap"]` |
| `context_files` | Files with the rules of the project | `["AGENTS.md", "CLAUDE.md"]` |

The team leads can change the usual values for all repositories. The bot ignores an unknown setting and a value of a
wrong type.

## What the bot does with your code

- The server of the bot keeps a copy of the repository. For a review, Claude, the model of Anthropic, reads the diff
  and the files that it needs.
- The model can only read and search files. It does not run your code or your tests, and it has no access to the web.
- The bot writes reviews, reactions, a comment about a delay and the status `pr-review`. It never pushes to a branch.
- Do not commit secrets. The bot marks some of them under "Sensitive changes", but it does not find all.
