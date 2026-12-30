import { useState } from 'react'
import film from './films/help.mp4'
import poster from './films/help.jpg'
import { Film, GuideHead, Part } from './parts'

const CHAPTERS = [
  { at: 3, name: 'It is a draft' },
  { at: 9.4, name: 'It is late' },
  { at: 15, name: 'It failed' },
]

interface Problem {
  sign: string
  name: string
  todo: string
  why: string
}

const FIRST: Problem = {
  sign: '👀', name: 'Eyes for a long time', todo: 'Wait, or ask your team lead',
  why: 'Other reviews run first. A team lead can move yours to the front.',
}

const PROBLEMS: Problem[] = [
  FIRST,
  {
    sign: '⏳', name: 'A comment about a delay', todo: 'Do nothing',
    why: 'The limit of the model is used up. The review starts later by itself.',
  },
  {
    sign: '🔴', name: 'Not ready', todo: 'Fix or answer the findings',
    why: 'No findings in it? Then read the verdict at the end of the review.',
  },
  {
    sign: '💬', name: 'Still red after my answer', todo: 'Push a commit, or ask for a new review',
    why: 'The bot has not read your answer yet. A team lead can request a review.',
  },
  {
    sign: '🟢', name: 'A person must approve', todo: 'Look at it with extra care',
    why: 'The bot found nothing. But the change is large, touches migrations, dependencies or CI, or another check did not pass.',
  },
  {
    sign: '❌', name: 'The review failed', todo: 'Tell your team lead',
    why: 'Three attempts failed. A team lead sees the error and can repeat the review.',
  },
  {
    sign: '🤷', name: 'Nothing at all', todo: 'See the list of skipped pull requests below',
    why: 'Not in the list? Wait 15 minutes: the bot looks for missed ones. Then tell your team lead.',
  },
  {
    sign: '🔁', name: 'The same wrong finding again', todo: 'Write a rule in AGENTS.md',
    why: 'Say what is intended. The bot reads the file from the main branch at every review.',
  },
]

export function Help() {
  const [problem, setProblem] = useState(FIRST)
  return (
    <>
      <GuideHead title="Something is wrong?" text="Find what you see, and do one thing." />
      <Film src={film} poster={poster} chapters={CHAPTERS}
        label="A film without sound: the bot passes a draft and comes when it is marked as ready, a late review goes on by itself, and a team lead repeats a failed review" />
      <Part title="What do you see?">
        <div className="guide-columns">
          <div className="guide-problems">
            {PROBLEMS.map((one) => (
              <button type="button" className="guide-choice" key={one.name} aria-pressed={one === problem}
                onClick={() => setProblem(one)}>
                <span className="guide-sign" aria-hidden="true">{one.sign}</span>{one.name}
              </button>
            ))}
          </div>
          <div className="guide-answer guide-answer-card" aria-live="polite">
            <span className="guide-big-sign" aria-hidden="true">{problem.sign}</span>
            <h3>{problem.todo}</h3>
            <p className="muted">{problem.why}</p>
          </div>
        </div>
      </Part>
      <Part title="The bot skips these pull requests" text="A team lead can request a review of any of them.">
        <ul className="guide-skipped">
          <li>Drafts</li>
          <li>"WIP" at the start of the title</li>
          <li>Label <code>no-review</code></li>
          <li>Opened by a bot account</li>
          <li>Older than the bot in this repository</li>
        </ul>
      </Part>
      <p className="guide-end">
        All details: <a href="https://github.com/cmdtorch/orca-pr-agent/blob/main/docs/for-developers.md" target="_blank"
          rel="noreferrer">the full guide on GitHub</a>
      </p>
    </>
  )
}
