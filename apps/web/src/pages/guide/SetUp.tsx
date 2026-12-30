import { useState } from 'react'
import film from './films/setup.mp4'
import poster from './films/setup.jpg'
import { CodeFile, Film, GuideCard, GuideHead, Next, Part } from './parts'

const CHAPTERS = [
  { at: 3, name: 'Install the App' },
  { at: 6.8, name: 'Add your rules' },
  { at: 13, name: 'See it work' },
]

const TASKS = [
  { name: 'Install the GitHub App', text: 'An owner of the repository does it. Ask your team lead for the link.' },
  { name: 'Add the rules of your project', text: 'Put AGENTS.md on the main branch. This improves the reviews most.' },
  { name: 'Open a small pull request', text: 'The bot must react within about a minute.' },
  {
    name: 'Wait before you make pr-review a required check',
    text: 'A skipped pull request gets no status, and GitHub then blocks its merge.',
  },
]

const RULES = `# Rules of this project

- Money is an integer number of cents. Never use float.
- Each endpoint under /api/ checks the permission.
- Each migration can be reverted.
- A text for users comes from locales/, not from the code.
`

export function SetUp() {
  return (
    <>
      <GuideHead title="Set up your repository"
        text="One person of the team does this once. Only the first step is necessary." />
      <Film src={film} poster={poster} chapters={CHAPTERS}
        label="A film without sound: a person installs the GitHub App, adds the file AGENTS.md with the rules of the team, and the bot finds code that breaks a rule" />
      <Part title="Your checklist">
        <div className="guide-columns guide-columns-even">
          <div className="guide-tasks">{TASKS.map((task) => <Task key={task.name} {...task} />)}</div>
          <CodeFile name="AGENTS.md" content={RULES}>
            <p className="muted">
              An example: replace the rules with your own. Write what a reader can check in the code. The bot reads the first
              500 lines.
            </p>
          </CodeFile>
        </div>
      </Part>
      <Part title="Good rules" text="A reader must be able to check a rule in the code.">
        <div className="guide-cards">
          <GuideCard title="Say it exactly" picture={(
            <>
              <span className="guide-chip guide-ok">"Money is an integer number of cents."</span>
              <span className="guide-chip guide-bad">"Write clean code."</span>
            </>
          )}>
            The bot can check the first rule. It cannot check the second.
          </GuideCard>
          <GuideCard title="Say what is intended"
            picture={<span className="guide-chip guide-ok">"Do not report the old style in legacy/."</span>}>
            Does the same wrong finding come again? Write a rule about it.
          </GuideCard>
          <GuideCard title="Put it on the main branch"
            picture={<><code>main</code><span className="muted">not the branch of the pull request</span></>}>
            A pull request cannot change the rules of its own review.
          </GuideCard>
        </div>
      </Part>
      <Next to="/guide/settings">Settings</Next>
    </>
  )
}

function Task({ name, text }: { name: string; text: string }) {
  const [isDone, setIsDone] = useState(false)
  return (
    <label className="guide-task">
      <input type="checkbox" checked={isDone} onChange={(event) => setIsDone(event.target.checked)} />
      <span><b>{name}</b><span className="muted">{text}</span></span>
    </label>
  )
}
