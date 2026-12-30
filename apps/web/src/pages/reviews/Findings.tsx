import type { Finding } from '../../api/types'
import { Badge, type Tone } from '../../ui/badge'
import { capitalize } from '../../ui/format'
import { Card } from '../../ui/section'

const SEVERITIES: Record<string, Tone> = { critical: 'bad', major: 'warning', minor: 'info' }

/** The categories whose name is more than their word. The review on GitHub has the same names. */
const CATEGORIES: Record<string, string> = { api: 'API contract', spec: 'Specification', rules: 'Team rule' }

export function Findings({ findings }: { findings: Finding[] }) {
  return (
    <section className="review-list">
      <h2>Findings</h2>
      {findings.length === 0 && <Card><p className="muted">The review has no findings.</p></Card>}
      {findings.map((finding, index) => <FindingCard key={index} finding={finding} />)}
    </section>
  )
}

function FindingCard({ finding }: { finding: Finding }) {
  const { severity, category, confidence, confirmed, title, text, file, line } = finding
  return (
    <Card className="review-part">
      <div className="between review-marks">
        <div className="row">
          <Badge tone={SEVERITIES[severity]}>{capitalize(severity)}</Badge>
          <Badge>{CATEGORIES[category] ?? capitalize(category)}</Badge>
          {!confirmed && <Badge>Not confirmed</Badge>}
        </div>
        <span className="review-confidence small muted">Confidence {confidence} of 10</span>
      </div>
      <h3>{title}</h3>
      <p className="mono muted">{file}:{line}</p>
      <p className="review-text">{text}</p>
    </Card>
  )
}
