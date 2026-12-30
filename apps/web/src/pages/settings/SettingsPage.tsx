import type { Settings } from '../../api/types'
import { Badge } from '../../ui/badge'
import { NONE } from '../../ui/format'
import { Card, PageHead, SectionState } from '../../ui/section'
import { COMMON_FIELDS, type SettingField } from '../../ui/settings-form/fields'
import { SaveButton, SettingsForm, SettingsSkeleton, useSettingsForm } from '../../ui/settings-form/settings-form'
import { Table } from '../../ui/table'

const SETTINGS: readonly SettingField[] = [
  { name: 'max_parallel', label: 'Reviews at one time', hint: '1 to 10, over all repositories', kind: 'number' },
  COMMON_FIELDS.quiet_minutes,
  COMMON_FIELDS.max_findings,
  { name: 'min_confidence', label: 'Smallest confidence', hint: '0 to 10', kind: 'number' },
  COMMON_FIELDS.language,
  { name: 'model', label: 'Model', kind: 'model' },
  { name: 'effort', label: 'Effort', kind: 'effort' },
  COMMON_FIELDS.skip_titles,
]

const APPROVAL = [
  { name: 'approve_max_changed_lines', label: 'Largest number of changed lines' },
  { name: 'approve_others', label: 'Approve pull requests of other authors' },
  { name: 'approve_needs_ci', label: 'Wait for the checks of GitHub' },
  { name: 'approve_block_sensitive', label: 'Never approve changes in' },
]

export function SettingsPage() {
  const state = useSettingsForm(SETTINGS)
  return (
    <>
      <PageHead title="Settings" text="Common values for all repositories. A change applies to the next review.">
        <SaveButton state={state} />
      </PageHead>
      <SectionState query={state.query} skeleton={<SettingsSkeleton lines={SETTINGS.length} />}>
        {({ settings }) => (
          <>
            <Card flush title="Reviews"><SettingsForm state={state} /></Card>
            <Approval settings={settings} />
          </>
        )}
      </SectionState>
    </>
  )
}

function Approval({ settings }: { settings: Settings['settings'] }) {
  return (
    <Card flush title="Automatic approval"
      aside={<Badge>Read-only. Only the server file changes it.</Badge>}>
      <Table label="Automatic approval" rows={APPROVAL} rowKey={({ name }) => name} columns={[
        { title: 'Setting', cell: ({ label }) => label },
        { title: 'Value', cell: ({ name }) => approvalText(name, settings[name]?.value) },
      ]} />
    </Card>
  )
}

function approvalText(name: string, value: unknown): string {
  if (typeof value === 'boolean') return value ? 'Yes' : 'No'
  if (Array.isArray(value)) return value.join(', ') || NONE
  if (typeof value !== 'number') return NONE
  return name === 'approve_max_changed_lines' && value === 0 ? 'No limit' : String(value)
}
