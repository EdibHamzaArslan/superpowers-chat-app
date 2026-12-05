import { useEffect, useRef } from 'react'
import type { Message } from '../api/types'
import MessageView from './MessageView'

export type Pending = {
  content: string
  text: string
  model: string
  /** Server message count when the send started; later server copies are hidden while pending. */
  baseCount: number
}

export default function MessageList({
  messages,
  pending,
}: {
  messages: Message[]
  pending: Pending | null
}) {
  const end = useRef<HTMLDivElement>(null)
  const shown = pending ? messages.slice(0, pending.baseCount) : messages
  const size = shown.length + (pending ? pending.text.length + 1 : 0)
  useEffect(() => {
    end.current?.scrollIntoView?.({ block: 'end' })
  }, [size])

  return (
    <div className="flex-1 space-y-6 overflow-y-auto p-6">
      {shown.map((m) => (
        <MessageView key={m.id} message={m} />
      ))}
      {pending && (
        <>
          <MessageView
            message={{
              id: -1,
              role: 'user',
              content: pending.content,
              provider: null,
              model: null,
              citations: [],
              status: 'complete',
              created_at: '',
            }}
          />
          <MessageView
            message={{
              id: -2,
              role: 'assistant',
              content: pending.text || '…',
              provider: null,
              model: pending.model,
              citations: [],
              status: 'complete',
              created_at: '',
            }}
          />
        </>
      )}
      <div ref={end} />
    </div>
  )
}
