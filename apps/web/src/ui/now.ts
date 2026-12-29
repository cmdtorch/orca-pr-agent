import { useQueryClient, type QueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { keys } from '../api/queries'
import type { Status } from '../api/types'

/** The present time of the server in milliseconds. It moves on each second and shows the component again. The clock of
 *  the device can be wrong, so its difference to the server counts. */
export function useNow(): number {
  const client = useQueryClient()
  const [now, setNow] = useState(() => timeOfServer(client))
  useEffect(() => {
    const timer = setInterval(() => setNow(timeOfServer(client)), 1000)
    return () => clearInterval(timer)
  }, [client])
  return now
}

function timeOfServer(client: QueryClient): number {
  const status = client.getQueryState<Status>(keys.status)
  return Date.now() + (status?.data ? Date.parse(status.data.now) - status.dataUpdatedAt : 0)
}
