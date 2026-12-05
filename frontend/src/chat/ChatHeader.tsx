import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { apiFetch } from '../api/client'
import type { ModelsEntry } from '../api/types'
import ModelPicker, { type Selection } from './ModelPicker'

function SystemPromptDialog({
  chatId,
  initial,
  onClose,
}: {
  chatId: number
  initial: string
  onClose(): void
}) {
  const [text, setText] = useState(initial)
  const queryClient = useQueryClient()
  const save = useMutation({
    mutationFn: () =>
      apiFetch(`/api/chats/${chatId}`, {
        method: 'PATCH',
        body: JSON.stringify({ system_prompt: text.trim() || null }),
      }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['chat', chatId] })
      onClose()
    },
  })
  return (
    <div
      role="dialog"
      aria-label="System prompt"
      className="absolute top-12 right-4 z-10 w-96 space-y-2 rounded border bg-white p-4 shadow"
    >
      <label className="block text-sm font-medium" htmlFor="system-prompt">
        System prompt
      </label>
      <textarea
        id="system-prompt"
        value={text}
        rows={5}
        maxLength={8000}
        onChange={(e) => setText(e.target.value)}
        className="w-full rounded border px-2 py-1"
      />
      {save.error && (
        <p className="text-sm text-red-600">
          Could not save the system prompt.
        </p>
      )}
      <div className="flex justify-end gap-2">
        <button onClick={onClose} className="rounded border px-3 py-1">
          Cancel
        </button>
        <button
          onClick={() => save.mutate()}
          disabled={save.isPending}
          className="rounded bg-black px-3 py-1 text-white disabled:opacity-50"
        >
          Save
        </button>
      </div>
    </div>
  )
}

export default function ChatHeader({
  chatId,
  systemPrompt,
  entries,
  value,
  onChange,
}: {
  chatId: number | null
  systemPrompt: string | null
  entries: ModelsEntry[]
  value: Selection | null
  onChange(v: Selection): void
}) {
  const [open, setOpen] = useState(false)
  return (
    <header className="relative flex items-center gap-2 border-b p-3">
      {value && (
        <ModelPicker entries={entries} value={value} onChange={onChange} />
      )}
      {chatId !== null && (
        <button
          aria-label="System prompt settings"
          onClick={() => setOpen((o) => !o)}
          className="ml-auto rounded border px-2 py-1"
        >
          ⚙
        </button>
      )}
      {open && chatId !== null && (
        <SystemPromptDialog
          chatId={chatId}
          initial={systemPrompt ?? ''}
          onClose={() => setOpen(false)}
        />
      )}
    </header>
  )
}
