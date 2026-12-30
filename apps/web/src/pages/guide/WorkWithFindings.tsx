import { useState } from 'react'
import film from './films/findings.mp4'
import poster from './films/findings.jpg'
import { Film, GuideCard, GuideHead, Next, Part } from './parts'

const CHAPTERS = [
  { at: 3, name: 'Take the fix' },
  { at: 8.1, name: 'Fix it yourself' },
  { at: 13.4, name: 'Answer it' },
]

export function WorkWithFindings() {
  return (
    <>
      <GuideHead title="Work with findings" text="Take the fix, write your own, or answer with a reason." />
      <Film src={film} poster={poster} chapters={CHAPTERS}
        label="A film without sound: three ways to a green status. One click takes the fix of the bot. A developer writes a fix and pushes it. A developer answers with a reason, and the bot reads the answer at its next review" />
      <Part title="Read a finding" text="Press a part of it to see what it means."><Finding /></Part>
      <Part title="After you act">
        <div className="guide-cards">
          <GuideCard title="The next review" picture={(
            <ul className="guide-results">
              <li><span className="guide-ok">Fixed</span>The problem is gone</li>
              <li><span className="guide-ok">Answered</span>Your reason is good</li>
              <li><span className="guide-bad">Still open</span>The status stays red</li>
            </ul>
          )}>
            It says what became of each finding. Then it lists only new problems.
          </GuideCard>
          <GuideCard title="A good answer has a reason" picture={(
            <>
              <span className="guide-chip guide-ok">"Intended: page 0 is the first page."</span>
              <span className="guide-chip guide-bad">"Not a problem."</span>
            </>
          )}>
            Say why the code is right. For a critical or major finding, closing the discussion is not enough.
          </GuideCard>
          <GuideCard title="Nothing to push?" picture={(
            <div className="guide-steps">
              <span>You answer</span><i aria-hidden="true">→</i><span>Team lead requests</span><i aria-hidden="true">→</i>
              <span className="guide-sign" role="img" aria-label="the review runs">🚀</span>
            </div>
          )}>
            The bot does not see your answer at once. Ask your team lead to request a review.
          </GuideCard>
        </div>
      </Part>
      <Next to="/guide/setup">Set up your repository</Next>
    </>
  )
}

const PARTS = {
  severity: { title: 'How serious it is', text: 'The first word tells you how fast you must act.' },
  body: { title: 'What goes wrong, and when', text: 'The bot names the case that breaks and says how to fix it.' },
  code: { title: 'The fix, ready to use', text: 'Read it before you take it. The bot did not run it.' },
  apply: {
    title: 'One click makes the commit',
    text: 'For several fixes in one commit, open "Files changed" and press "Add suggestion to batch".',
  },
}

/** A finding as GitHub shows it. Each part of it is a button that explains the part. */
function Finding() {
  const [part, setPart] = useState<keyof typeof PARTS>('severity')
  const button = (name: keyof typeof PARTS) => ({
    type: 'button' as const,
    className: `guide-choice guide-finding-${name}`,
    'aria-pressed': name === part,
    onClick: () => setPart(name),
  })
  return (
    <div className="guide-columns">
      <div className="guide-file guide-finding">
        <div className="guide-file-head"><span>sandbox/orders.py</span></div>
        <pre className="guide-ok">{'12  """The first page has the number 1."""\n13  start = page * size'}</pre>
        <div className="guide-finding-parts">
          <button {...button('severity')}><span><span className="guide-major">Major</span> · Bug: First page is skipped</span></button>
          <button {...button('body')}>
            <span>
              Page 1 shows orders 21-40, and the first 20 orders are never shown. Subtract 1 from <code>page</code> before
              multiplying.
            </span>
          </button>
          <button {...button('code')}>
            <code className="guide-bad">- start = page * size</code>
            <code className="guide-ok">+ start = (page - 1) * size</code>
          </button>
          <button {...button('apply')}>Commit suggestion</button>
        </div>
      </div>
      <div className="guide-answer" aria-live="polite">
        <h3>{PARTS[part].title}</h3>
        <p className="muted">{PARTS[part].text}</p>
        {part === 'severity' && (
          <dl>
            <dt className="guide-critical">Critical</dt><dd>Lost data, a security hole, wrong money</dd>
            <dt className="guide-major">Major</dt><dd>Wrong behaviour in a real case</dd>
            <dt className="guide-minor">Minor</dt><dd>A small problem, the merge is safe</dd>
          </dl>
        )}
      </div>
    </div>
  )
}
