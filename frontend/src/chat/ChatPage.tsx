import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import { useLocation, useNavigate, useParams } from 'react-router-dom'
import { apiFetch } from '../api/client'
import { streamMessage } from '../api/stream'
import type { ChatDetail, ChatSummary, ModelsEntry } from '../api/types'
import ChatHeader from './ChatHeader'
import Composer from './Composer'
import MessageList, { type Pending } from './MessageList'
import type { Selection } from './ModelPicker'
import Sidebar from './Sidebar'
import { useModels } from './useModels'

type InitialSend = { content: string; selection: Selection }

const NO_PROVIDER =
  'Add an API key in Settings or wait for Ollama to finish downloading its model'

function defaultSelection(
  entries: ModelsEntry[],
  chat: ChatDetail | undefined,
): Selection | null {
  const last = entries.find(
    (e) => e.available && e.provider === chat?.last_provider,
  )
  if (last && chat?.last_model)
    return { provider: last.provider, model: chat.last_model }
  const first = entries.find((e) => e.available)
  return first
    ? { provider: first.provider, model: first.models[0] ?? '' }
    : null
}

function ChatPane({ chatId }: { chatId: number | null }) {
  const navigate = useNavigate()
  const location = useLocation()
  const queryClient = useQueryClient()
  const initial = (location.state as { initial?: InitialSend } | null)?.initial
  const { data: entries } = useModels()
  const { data: chat } = useQuery({
    queryKey: ['chat', chatId],
    queryFn: () => apiFetch<ChatDetail>(`/api/chats/${chatId}`),
    enabled: chatId !== null,
  })
  const [picked, setPicked] = useState<Selection | null>(
    initial?.selection ?? null,
  )
  const [pending, setPending] = useState<Pending | null>(null)
  const [sendError, setSendError] = useState<string | null>(null)
  const abortRef = useRef<AbortController | null>(null)
  const startedInitial = useRef(false)

  const selection = picked ?? (entries ? defaultSelection(entries, chat) : null)

  async function run(id: number, content: string, sel: Selection) {
    const ctrl = new AbortController()
    abortRef.current = ctrl
    setSendError(null)
    setPending({
      content,
      text: '',
      model: sel.model,
      baseCount:
        queryClient.getQueryData<ChatDetail>(['chat', id])?.messages.length ??
        0,
    })
    await streamMessage(
      id,
      { content, provider: sel.provider, model: sel.model },
      {
        onToken: (t) => setPending((p) => p && { ...p, text: p.text + t }),
        onDone: () => {},
        onError: setSendError,
      },
      ctrl.signal,
    )
    // After Stop the server saves the partial text asynchronously; give it a moment.
    if (ctrl.signal.aborted) await new Promise((r) => setTimeout(r, 500))
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: ['chats'] }),
      queryClient.invalidateQueries({ queryKey: ['chat', id] }),
    ])
    abortRef.current = null
    setPending(null)
  }

  useEffect(() => {
    if (!initial || chatId === null || startedInitial.current) return
    startedInitial.current = true
    navigate(location.pathname, { replace: true, state: null })
    void run(chatId, initial.content, initial.selection)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  async function send(content: string) {
    if (!selection) return
    if (chatId !== null) return run(chatId, content, selection)
    try {
      const created = await apiFetch<ChatSummary>('/api/chats', {
        method: 'POST',
        body: JSON.stringify({}),
      })
      await queryClient.invalidateQueries({ queryKey: ['chats'] })
      navigate(`/c/${created.id}`, {
        state: { initial: { content, selection } },
      })
    } catch {
      setSendError('Could not create the chat.')
    }
  }

  if (!entries || (chatId !== null && !chat)) {
    return <main className="flex-1 p-6 text-gray-500">Loading…</main>
  }

  return (
    <main className="flex min-w-0 flex-1 flex-col">
      <ChatHeader
        chatId={chatId}
        systemPrompt={chat?.system_prompt ?? null}
        entries={entries}
        value={selection}
        onChange={setPicked}
      />
      {chatId === null && !pending ? (
        <div className="flex flex-1 items-center justify-center p-6 text-gray-500">
          {selection ? 'How can I help?' : NO_PROVIDER}
        </div>
      ) : (
        <MessageList messages={chat?.messages ?? []} pending={pending} />
      )}
      {chatId !== null && !selection && (
        <p className="px-6 py-2 text-sm text-gray-600">{NO_PROVIDER}</p>
      )}
      {sendError && (
        <p role="alert" className="px-6 py-2 text-sm text-red-600">
          {sendError}
        </p>
      )}
      <Composer
        streaming={pending !== null}
        disabled={!selection || !selection.model}
        onSend={(c) => void send(c)}
        onStop={() => abortRef.current?.abort()}
      />
    </main>
  )
}

export default function ChatPage() {
  const { chatId } = useParams()
  const id = chatId ? Number(chatId) : null
  return (
    <div className="flex h-screen">
      <Sidebar />
      <ChatPane key={id ?? 'new'} chatId={id} />
    </div>
  )
}
