import { useState } from 'react'
import { CheckField, SelectField } from '../../ui/fields'
import film from './films/settings.mp4'
import poster from './films/settings.jpg'
import { CodeFile, Film, GuideCard, GuideHead, Next, Part } from './parts'

const CHAPTERS = [
  { at: 3, name: 'Language' },
  { at: 7.8, name: 'Quiet time' },
  { at: 13.7, name: 'Files to leave out' },
]

/** The usual list, as in `auto-review/config.json`. A list of a repository replaces it, so the file that the page makes
 *  must hold all of it. */
const USUAL_DIFF_IGNORE = ['*.lock', 'package-lock.json', 'pnpm-lock.yaml', '*.min.js', '*.min.css', '*.map', '*.snap']

const LANGUAGES = ['English', 'Russian', 'Azerbaijani', 'German']
const MINUTES = [1, 5, 15, 30].map((minutes) => ({
  value: String(minutes), text: minutes === 1 ? '1 minute' : `${minutes} minutes`,
}))

export function GuideSettings() {
  return (
    <>
      <GuideHead title="Settings" text="You need them only when the usual settings do not fit your team." />
      <Film src={film} poster={poster} chapters={CHAPTERS}
        label="A film without sound: the findings change from English to German, the bot waits for the last commit, generated files are left out, and all of it is in the file .pr-review.json" />
      <Part title="Make your file"
        text="Choose, then copy the file to the main branch of your repository. Your team leads set the usual values.">
        <Builder />
      </Part>
      <Part title="Good to know">
        <div className="guide-cards">
          <GuideCard title="A list replaces the usual list"
            picture={<><code>["*.lock", "*.map"]</code><span className="muted">replaced, not extended</span></>}>
            The file above already keeps the usual values.
          </GuideCard>
          <GuideCard title="A change needs some time" picture={<b className="guide-big-text">15 min</b>}>
            The bot reads the file again every 15 minutes.
          </GuideCard>
          <GuideCard title="Skip one pull request" picture={<code>no-review</code>}>
            Give it this label. You need no setting for it.
          </GuideCard>
        </div>
      </Part>
      <Next to="/guide/help">Something is wrong?</Next>
    </>
  )
}

/** Makes `.pr-review.json` with only the chosen values. The page does not know the usual ones: the team leads can have
 *  changed them. So it also writes a value that is the usual one at the start of the product. */
function Builder() {
  const [language, setLanguage] = useState('')
  const [minutes, setMinutes] = useState('')
  const [most, setMost] = useState('')
  const [withDrafts, setWithDrafts] = useState(false)
  const [withoutGenerated, setWithoutGenerated] = useState(false)
  const settings = {
    ...(language && { language }),
    ...(minutes && { quiet_minutes: Number(minutes) }),
    ...(most && { max_findings: Number(most) }),
    ...(withDrafts && { skip_drafts: false }),
    ...(withoutGenerated && { diff_ignore: [...USUAL_DIFF_IGNORE, 'src/generated/*'] }),
  }
  const hasChanges = Object.keys(settings).length > 0
  return (
    <div className="guide-columns guide-columns-even">
      <div className="guide-fields">
        <SelectField label="Language of the findings" all="As usual" options={LANGUAGES} value={language} onChange={setLanguage} />
        <SelectField label="Wait after the last commit" all="As usual" options={MINUTES} value={minutes} onChange={setMinutes} />
        <SelectField label="Most findings in one review" all="As usual" options={['5', '10', '20']} value={most} onChange={setMost} />
        <CheckField label="Review drafts too" value={withDrafts} onChange={setWithDrafts} />
        <CheckField label="Leave out src/generated/" value={withoutGenerated} onChange={setWithoutGenerated} />
      </div>
      <CodeFile name=".pr-review.json" content={hasChanges ? `${JSON.stringify(settings, null, 2)}\n` : undefined}>
        {!hasChanges && <p>You use the usual settings. You need no file.</p>}
      </CodeFile>
    </div>
  )
}
