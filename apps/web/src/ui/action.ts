import { useMutation, useQueryClient, type QueryKey } from '@tanstack/react-query'
import { useRef } from 'react'
import type { ApiError } from '../api/client'
import { useMessages } from './messages'

export interface ActionOptions<Answer> {
  /** What the action changes, as names of `keys`. It loads again, also after a refusal. */
  refresh?: readonly QueryKey[]
  onDone?: (answer: Answer) => void
  /** Without it the text of the error shows as a message. */
  onFailed?: (error: ApiError) => void
}

/** A change on the server. `run` does nothing while an earlier run goes on. `isRunning` stays true until the changed
 *  data is on the page, so nobody presses a button of old data. */
export function useAction<Input = void, Answer = unknown>(
  send: (input: Input) => Promise<Answer>,
  { refresh = [], onDone, onFailed }: ActionOptions<Answer> = {},
) {
  const client = useQueryClient()
  const messages = useMessages()
  const goesOn = useRef(false)
  const reload = () => Promise.all(refresh.map((queryKey) => client.invalidateQueries({ queryKey })))
  const { mutateAsync, isPending } = useMutation<Answer, ApiError, Input>({
    mutationFn: send,
    onSuccess: async (answer) => {
      onDone?.(answer)
      await reload()
    },
    onError: (error) => {
      if (error.status === 401) return // the sign-in page opens
      if (onFailed) onFailed(error)
      else messages.fail(error.message)
      void reload()
    },
  })
  const run = (input: Input) => {
    if (goesOn.current) return
    goesOn.current = true
    mutateAsync(input).catch(() => {}).finally(() => { goesOn.current = false })
  }
  return { run, isRunning: isPending }
}
