import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { blockAccount, unblockAccount } from '../../api/actions'
import { accountsQuery, keys } from '../../api/queries'
import type { Account } from '../../api/types'
import { useLogin } from '../../app/session'
import { Badge } from '../../ui/badge'
import { ActionButton, Button } from '../../ui/button'
import { ConfirmDialog } from '../../ui/dialog'
import { formatTime, plural } from '../../ui/format'
import { useNow } from '../../ui/now'
import { Card, PageHead, SectionState, TableSkeleton } from '../../ui/section'
import { Table } from '../../ui/table'
import { ChangePasswordDialog } from './ChangePasswordDialog'
import { NewAccountDialog } from './NewAccountDialog'
import { NewPasswordDialog } from './NewPasswordDialog'

type OpenDialog = { name: 'new account' | 'own password' } | { name: 'new password' | 'block'; login: string }

export function AccountsPage() {
  const query = useQuery(accountsQuery())
  const [dialog, setDialog] = useState<OpenDialog | null>(null)
  const close = () => setDialog(null)
  return (
    <>
      <PageHead title="Accounts" text="Every team lead can do everything, also manage the accounts.">
        <Button tone="primary" icon="add" onClick={() => setDialog({ name: 'new account' })}>New account</Button>
      </PageHead>
      <SectionState query={query} skeleton={<TableSkeleton />}>
        {(accounts) => (
          <Card flush title={plural(accounts.length, 'account')}>
            <AccountsTable accounts={accounts} onOpen={setDialog} />
          </Card>
        )}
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

function AccountsTable({ accounts, onOpen }: { accounts: Account[]; onOpen: (dialog: OpenDialog) => void }) {
  const me = useLogin()
  const now = useNow()
  return (
    <Table label="Accounts" rows={accounts} rowKey={({ login }) => login} columns={[
      { title: 'Login', cell: ({ login }) => (
        <><span className="mono">{login}</span>{login === me && <> <Badge tone="info">You</Badge></>}</>
      ) },
      { title: 'State', cell: ({ state }) => (
        state === 'active' ? <Badge tone="ok">Active</Badge> : <Badge tone="bad">Blocked</Badge>
      ) },
      { title: 'Last sign-in', cell: ({ last_sign_in_at: at }) => (at ? formatTime(at, now) : 'Never') },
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
