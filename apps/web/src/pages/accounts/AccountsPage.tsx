import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { blockAccount, unblockAccount } from '../../api/actions'
import { accountsQuery, keys } from '../../api/queries'
import type { Account } from '../../api/types'
import { useLogin } from '../../app/session'
import { Badge } from '../../ui/badge'
import { ActionButton, Button } from '../../ui/button'
import { ConfirmDialog } from '../../ui/dialog'
import { SearchField, SelectField } from '../../ui/fields'
import { useFilters, type Sorting } from '../../ui/filters'
import { formatTime, plural } from '../../ui/format'
import { useLocalList } from '../../ui/local-list'
import { useNow } from '../../ui/now'
import { Pager } from '../../ui/pager'
import { Card, Empty, PageHead, SectionState, TableSkeleton } from '../../ui/section'
import { Table } from '../../ui/table'
import { ChangePasswordDialog } from './ChangePasswordDialog'
import { NewAccountDialog } from './NewAccountDialog'
import { NewPasswordDialog } from './NewPasswordDialog'

type OpenDialog = { name: 'new account' | 'own password' } | { name: 'new password' | 'block'; login: string }

const STATE_CHOICES = [{ value: 'active', text: 'Active' }, { value: 'blocked', text: 'Blocked' }]

const SORTS = {
  login: ({ login }: Account) => login,
  state: ({ state }: Account) => state,
  last_sign_in: ({ last_sign_in_at: at }: Account) => at && Date.parse(at),
}
const SORT_KEYS = Object.keys(SORTS) as (keyof typeof SORTS)[]

export function AccountsPage() {
  const query = useQuery(accountsQuery())
  const filters = useFilters(['search', 'state'], { sorts: SORT_KEYS, first: { sort: 'login', direction: 'asc' } })
  const { values, set } = filters
  const list = useLocalList({
    rows: query.data, filters, sorts: SORTS,
    searched: ({ login }) => login,
    matches: ({ state }) => !values.state || state === values.state,
  })
  const [dialog, setDialog] = useState<OpenDialog | null>(null)
  const close = () => setDialog(null)
  return (
    <>
      <PageHead title="Accounts" text="Every team lead can do everything, also manage the accounts.">
        <Button tone="primary" icon="add" onClick={() => setDialog({ name: 'new account' })}>New account</Button>
      </PageHead>
      <div className="filters">
        <SearchField {...filters.search} placeholder="Login" />
        <SelectField label="State" all="All states" value={values.state} options={STATE_CHOICES}
          onChange={(state) => set({ state })} />
      </div>
      <SectionState query={query} skeleton={<TableSkeleton />}>
        {() => (list.total === 0 ? (
          <Empty icon="account" title="No accounts found" text="Nothing matches the search and the filters.">
            <Button onClick={filters.clear}>Clear filters</Button>
          </Empty>
        ) : (
          <Card flush title={plural(list.total, 'account')}>
            <AccountsTable accounts={list.rows} sorting={list.sorting} onOpen={setDialog} />
            <Pager {...list.pager} />
          </Card>
        ))}
      </SectionState>
      {dialog?.name === 'new account' && <NewAccountDialog onClose={close} />}
      {dialog?.name === 'own password' && <ChangePasswordDialog onClose={close} />}
      {dialog?.name === 'new password' && <NewPasswordDialog login={dialog.login} onClose={close} />}
      {dialog?.name === 'block' && (
        <ConfirmDialog title={`Block ${dialog.login}?`} confirm="Block" keep="Keep it active"
          action={() => blockAccount(dialog.login)} refresh={[keys.accounts]} onClose={close}>
          <p>{dialog.login} is signed out at once and cannot sign in again.</p>
          <p className="muted">You can unblock the account later. The password stays the same.</p>
        </ConfirmDialog>
      )}
    </>
  )
}

function AccountsTable({ accounts, sorting, onOpen }:
  { accounts: Account[]; sorting: Sorting | undefined; onOpen: (dialog: OpenDialog) => void }) {
  const me = useLogin()
  const now = useNow()
  return (
    <Table label="Accounts" rows={accounts} rowKey={({ login }) => login} sorting={sorting} columns={[
      { title: 'Login', sort: 'login', cell: ({ login }) => (
        <><span className="mono">{login}</span>{login === me && <> <Badge tone="info">You</Badge></>}</>
      ) },
      { title: 'State', sort: 'state', cell: ({ state }) => (
        state === 'active' ? <Badge tone="ok">Active</Badge> : <Badge tone="bad">Blocked</Badge>
      ) },
      { title: 'Last sign-in', sort: 'last_sign_in', first: 'desc', cell: ({ last_sign_in_at: at }) => (
        at ? formatTime(at, now) : 'Never'
      ) },
      { title: '', cell: ({ login, state }) => (
        login === me ? <Button onClick={() => onOpen({ name: 'own password' })}>Change password</Button> : (
          <>
            <Button onClick={() => onOpen({ name: 'new password', login })}>New password</Button>
            {state === 'active'
              ? <Button tone="danger" onClick={() => onOpen({ name: 'block', login })}>Block</Button>
              : <ActionButton action={() => unblockAccount(login)} refresh={[keys.accounts]}>Unblock</ActionButton>}
          </>
        )
      ) },
    ]} />
  )
}
