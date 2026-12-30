import { QueryClientProvider, useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { createBrowserRouter, Navigate, Outlet, RouterProvider, ScrollRestoration, type RouteObject } from 'react-router'
import { sessionQuery } from '../api/queries'
import { AccountsPage } from '../pages/accounts/AccountsPage'
import { Guide } from '../pages/guide/Guide'
import { GuideSettings } from '../pages/guide/GuideSettings'
import { Help } from '../pages/guide/Help'
import { HowItWorks } from '../pages/guide/HowItWorks'
import { SetUp } from '../pages/guide/SetUp'
import { WorkWithFindings } from '../pages/guide/WorkWithFindings'
import { LogPage } from '../pages/log/LogPage'
import { OverviewPage } from '../pages/overview/OverviewPage'
import { PullRequestsPage } from '../pages/pull-requests/PullRequestsPage'
import { QueuePage } from '../pages/queue/QueuePage'
import { RepositoriesPage } from '../pages/repositories/RepositoriesPage'
import { RulesPage } from '../pages/repositories/RulesPage'
import { ReviewPage } from '../pages/reviews/ReviewPage'
import { ReviewsPage } from '../pages/reviews/ReviewsPage'
import { SettingsPage } from '../pages/settings/SettingsPage'
import { SignInPage } from '../pages/sign-in/SignInPage'
import { SubscriptionPage } from '../pages/subscription/SubscriptionPage'
import { LinkButton } from '../ui/button'
import { MessagesProvider } from '../ui/messages'
import { Empty, PageHead } from '../ui/section'
import { createQueryClient } from './session'
import { Shell } from './shell'

const ROUTES: RouteObject[] = [
  { path: '/sign-in', element: <SignIn /> },
  {
    path: '/guide', // for everybody, without a session
    element: <Guide />,
    children: [
      { index: true, element: <HowItWorks /> },
      { path: 'findings', element: <WorkWithFindings /> },
      { path: 'setup', element: <SetUp /> },
      { path: 'settings', element: <GuideSettings /> },
      { path: 'help', element: <Help /> },
      { path: '*', element: <Navigate to="/guide" replace /> },
    ],
  },
  {
    element: <SignedIn />,
    children: [{
      errorElement: <BrokenPage />,
      children: [
        { path: '/', element: <OverviewPage /> },
        { path: '/queue', element: <QueuePage /> },
        { path: '/reviews', element: <ReviewsPage /> },
        { path: '/reviews/:id', element: <ReviewPage /> },
        { path: '/pull-requests', element: <PullRequestsPage /> },
        { path: '/repositories', element: <RepositoriesPage /> },
        { path: '/repositories/:owner/:name', element: <RulesPage /> },
        { path: '/subscription', element: <SubscriptionPage /> },
        { path: '/log', element: <LogPage /> },
        { path: '/settings', element: <SettingsPage /> },
        { path: '/accounts', element: <AccountsPage /> },
        { path: '*', element: <UnknownPage /> },
      ],
    }],
  },
]

export function App() {
  const [client] = useState(createQueryClient)
  const [router] = useState(() => createBrowserRouter(ROUTES))
  return (
    <QueryClientProvider client={client}>
      <RouterProvider router={router} />
    </QueryClientProvider>
  )
}

/** Every page, or the sign-in page at the same address. While the server has not said who is signed in, the page shows
 *  its placeholders: it has no data without a session. */
function SignedIn() {
  const { data: session } = useQuery(sessionQuery())
  if (session === null) return <SignInPage />
  return (
    <MessagesProvider>
      <Shell><Outlet /></Shell>
      <ScrollRestoration />
    </MessagesProvider>
  )
}

function SignIn() {
  const { data: session, isPending } = useQuery(sessionQuery())
  if (session) return <Navigate to="/" replace />
  return isPending ? null : <SignInPage />
}

function UnknownPage() {
  return (
    <>
      <PageHead title="This page does not exist" />
      <div><LinkButton to="/">Go to the overview</LinkButton></div>
    </>
  )
}

/** A mistake in the code of one page. The navigation stays. */
function BrokenPage() {
  return <Empty icon="warning" title="This page has an error" text="Reload the page or open another section." />
}
