import { useQuery, type QueryKey } from '@tanstack/react-query'
import { useState } from 'react'
import { requestReview } from '../../api/actions'
import { repositoriesQuery } from '../../api/queries'
import { FormDialog } from '../../ui/dialog'
import { SelectField, TextField } from '../../ui/fields'
import { useForm } from '../../ui/form'

/** Asks for a review of any open pull request of a repository that is on. */
export function RequestReviewDialog({ refresh, onClose }: { refresh: readonly QueryKey[]; onClose: () => void }) {
  const { data, error, isPending } = useQuery(repositoriesQuery())
  const names = (data ?? []).filter((repository) => repository.is_on).map((repository) => repository.name)
  const [chosen, setChosen] = useState<string | null>(null)
  const [number, setNumber] = useState('')
  const repository = chosen ?? names[0] ?? ''
  const form = useForm({
    fields: ['repository', 'number'],
    check: () => ({
      ...(!repository && { repository: 'Choose a repository' }),
      ...(!/^0*[1-9]\d*$/.test(number.trim()) && { number: 'Enter the number of the pull request' }),
    }),
    send: () => requestReview(repository, Number(number)),
    refresh,
    onDone: onClose,
  })
  return (
    <FormDialog title="Request a review" submit="Request" form={form} onClose={onClose}>
      <SelectField label="Repository" options={names} value={repository} onChange={setChosen}
        all={names.length > 0 ? undefined : isPending ? 'Loading' : error ? '—' : 'No repository is on'}
        error={data ? form.errors.repository : error?.message ?? form.errors.repository} />
      <TextField label="Number of the pull request" inputMode="numeric" autoComplete="off" value={number}
        onChange={setNumber} error={form.errors.number} />
      <p className="muted">The review starts before the ones that nobody asked for. Skip rules do not count.</p>
    </FormDialog>
  )
}
