import { useParams } from 'react-router'
import { ApiError } from '../../api/client'
import { LinkButton } from '../../ui/button'
import { BackLink, Card, Empty, PageHead, SectionState } from '../../ui/section'
import { COMMON_FIELDS, type SettingField } from '../../ui/settings-form/fields'
import { SaveButton, SettingsForm, SettingsSkeleton, useSettingsForm } from '../../ui/settings-form/settings-form'
import './repositories.css'

const EXPRESSIONS = { hint: 'Regular expressions, one on each line', kind: 'expressions' } as const

const RULES: readonly SettingField[] = [
  COMMON_FIELDS.max_findings,
  {
    name: 'min_confidence', label: 'Smallest confidence', kind: 'number',
    hint: '0 to 10. A finding below it is marked as not confirmed.',
  },
  COMMON_FIELDS.language,
  COMMON_FIELDS.quiet_minutes,
  { name: 'skip_drafts', label: 'Skip drafts', kind: 'switch' },
  COMMON_FIELDS.skip_titles,
  { name: 'skip_base_branches', label: 'Skip base branches', ...EXPRESSIONS },
  { name: 'skip_head_branches', label: 'Skip head branches', ...EXPRESSIONS },
  { name: 'skip_authors', label: 'Skip authors', hint: 'Logins, one on each line', kind: 'texts' },
  { name: 'skip_labels', label: 'Skip labels', hint: 'One on each line', kind: 'texts' },
  { name: 'diff_ignore', label: 'Files left out of the diff', hint: 'Patterns, one on each line', kind: 'texts' },
  { name: 'context_files', label: 'Files the reviewer reads first', hint: 'Paths, one on each line', kind: 'texts' },
]

export function RulesPage() {
  const { owner, name } = useParams()
  const repository = `${owner}/${name}`
  return <Rules key={repository} repository={repository} /> // another repository begins with empty changes
}

function Rules({ repository }: { repository: string }) {
  const state = useSettingsForm(RULES, repository)
  const { error } = state.query
  const isMissing = error instanceof ApiError && error.status === 404
  return (
    <>
      <BackLink to="/repositories">Repositories</BackLink>
      <div className="rules-head">
        <PageHead title={repository} text="A change applies to the next review that starts.">
          {!isMissing && <SaveButton state={state} />}
        </PageHead>
      </div>
      <SectionState query={state.query} skeleton={<SettingsSkeleton lines={RULES.length} />}
        missing={(
          <Empty icon="repositories" title="The repository does not exist"
            text="The GitHub App is not installed on a repository with this name.">
            <LinkButton to="/repositories">Go to the repositories</LinkButton>
          </Empty>
        )}>
        {() => (
          <Card flush title="Rules"
            aside={<span className="rules-hint">The place on the right shows where the value comes from</span>}>
            <SettingsForm state={state} />
          </Card>
        )}
      </SectionState>
    </>
  )
}
