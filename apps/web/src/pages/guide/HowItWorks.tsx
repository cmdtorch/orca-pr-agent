import film from './films/how-it-works.mp4'
import poster from './films/how-it-works.jpg'
import { Film, GuideCard, GuideHead, Next, Part } from './parts'

const CHAPTERS = [
  { at: 4.2, name: 'It waits', sign: '👀' },
  { at: 8.4, name: 'The bot reads', sign: '🚀' },
  { at: 13, name: 'A problem', sign: '🔴' },
  { at: 17.4, name: 'You take the fix', sign: '👆' },
  { at: 21.7, name: 'No problems', sign: '🟢' },
  { at: 26, name: 'A person approves', sign: '👤' },
]

const STATUSES = [
  { tone: 'ok', name: 'No problems found', text: 'The bot found nothing to fix. A colleague still looks at it.' },
  {
    tone: 'ok', name: 'A person must approve',
    text: 'Look with care: the change is large, touches migrations, dependencies or CI, or another check did not pass.',
  },
  { tone: 'warning', name: 'Review in progress', text: 'Wait. The review comes by itself.' },
  {
    tone: 'bad', name: 'Not ready: 1 critical, 2 minor',
    text: 'Fix the findings or answer them. One minor finding is enough for red.',
  },
]

export function HowItWorks() {
  return (
    <>
      <GuideHead title="How the review bot works"
        text="You open a pull request on GitHub. The bot reviews it. You need no account." />
      <Film src={film} poster={poster} chapters={CHAPTERS}
        label="A film without sound: a pull request waits in the queue, the bot reviews it and marks a problem, one click takes the fix, the status becomes green and a person approves" />
      <Part title="Signs on your pull request" text="Each one goes away by itself.">
        <div className="guide-cards">
          <GuideCard title="It waits" picture={<Sign>👀</Sign>}>
            Your review is in the queue. The bot does one review of a repository at a time.
          </GuideCard>
          <GuideCard title="It runs" picture={<Sign>🚀</Sign>}>The bot reads the change and the code around it.</GuideCard>
          <GuideCard title="It is late" picture={<Sign>⏳</Sign>}>
            The limit of the model is used up. The review starts later by itself.
          </GuideCard>
        </div>
      </Part>
      <Part title={<>Colours of <code>pr-review</code></>}>
        <ul className="guide-statuses">
          {STATUSES.map(({ tone, name, text }) => (
            <li key={name} className={`guide-${tone}`}><b>{name}</b><span>{text}</span></li>
          ))}
        </ul>
      </Part>
      <Part title="The bot never does this">
        <div className="guide-cards">
          <GuideCard title="Merge" picture={<span className="guide-chip">Merge pull request</span>}>
            A person decides. Green is no approval.
          </GuideCard>
          <GuideCard title="Push to your branch" picture={<code>git push</code>}>
            Only your click on "Commit suggestion" changes code.
          </GuideCard>
          <GuideCard title="Run your code" picture={<code>npm test</code>}>
            Claude, the model of Anthropic, only reads the files.
          </GuideCard>
        </div>
      </Part>
      <Next to="/guide/findings">Work with findings</Next>
    </>
  )
}

function Sign({ children }: { children: string }) {
  return <span className="guide-big-sign" aria-hidden="true">{children}</span>
}
