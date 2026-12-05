import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { ApiError, apiFetch } from '../api/client'
import type { KeyInfo, Provider } from '../api/types'

const PROVIDERS: { id: Provider; name: string }[] = [
  { id: 'anthropic', name: 'Claude' },
  { id: 'openai', name: 'OpenAI' },
  { id: 'gemini', name: 'Gemini' },
  { id: 'groq', name: 'Groq' },
  { id: 'openrouter', name: 'OpenRouter' },
  { id: 'huggingface', name: 'Hugging Face' },
]

function errorText(e: unknown) {
  return e instanceof ApiError ? e.detail : 'Something went wrong'
}

function KeyRow({
  provider,
  name,
  info,
}: {
  provider: Provider
  name: string
  info: KeyInfo | undefined
}) {
  const [key, setKey] = useState('')
  const queryClient = useQueryClient()
  const path = `/api/keys/${provider}`

  function refresh() {
    queryClient.invalidateQueries({ queryKey: ['keys'] })
    queryClient.invalidateQueries({ queryKey: ['models'] })
  }

  const save = useMutation({
    mutationFn: () =>
      apiFetch<KeyInfo>(path, { method: 'PUT', body: JSON.stringify({ key }) }),
    onSuccess: () => {
      setKey('')
      test.reset()
      refresh()
    },
  })
  const test = useMutation({
    mutationFn: () =>
      apiFetch<{ ok: boolean; error: string | null }>(`${path}/test`, {
        method: 'POST',
      }),
  })
  const remove = useMutation({
    mutationFn: () => apiFetch<void>(path, { method: 'DELETE' }),
    onSuccess: () => {
      test.reset()
      refresh()
    },
  })

  const message = save.error
    ? errorText(save.error)
    : remove.error
      ? errorText(remove.error)
      : test.error
        ? errorText(test.error)
        : test.data
          ? test.data.ok
            ? '✓'
            : test.data.error
          : null

  return (
    <li className="space-y-1 py-3">
      <div className="flex items-center gap-2">
        <span className="w-32 font-medium">{name}</span>
        <span className="w-20 text-sm text-gray-600">
          {info ? `••••${info.last4}` : 'Not set'}
        </span>
        <input
          type="password"
          aria-label={`${name} API key`}
          value={key}
          onChange={(e) => setKey(e.target.value)}
          autoComplete="off"
          className="flex-1 rounded border px-2 py-1"
        />
        <button
          aria-label={`Save ${name} key`}
          onClick={() => save.mutate()}
          disabled={!key || save.isPending}
          className="rounded bg-black px-3 py-1 text-white disabled:opacity-50"
        >
          Save
        </button>
        {info && (
          <>
            <button
              aria-label={`Test ${name} key`}
              onClick={() => test.mutate()}
              disabled={test.isPending}
              className="rounded border px-3 py-1 disabled:opacity-50"
            >
              Test
            </button>
            <button
              aria-label={`Delete ${name} key`}
              onClick={() => remove.mutate()}
              disabled={remove.isPending}
              className="rounded border px-3 py-1 disabled:opacity-50"
            >
              Delete
            </button>
          </>
        )}
      </div>
      {message && <p className="text-sm">{message}</p>}
    </li>
  )
}

export default function SettingsPage() {
  const {
    data: keys,
    isPending,
    error,
  } = useQuery({
    queryKey: ['keys'],
    queryFn: () => apiFetch<KeyInfo[]>('/api/keys'),
  })

  return (
    <main className="mx-auto max-w-3xl space-y-4 p-8">
      <Link to="/" className="text-sm underline">
        Back
      </Link>
      <h1 className="text-2xl font-bold">Settings</h1>
      <h2 className="font-semibold">API keys</h2>
      {isPending ? (
        <p>Loading…</p>
      ) : error ? (
        <p role="alert" className="text-sm text-red-600">
          {errorText(error)}
        </p>
      ) : (
        <ul className="divide-y">
          {PROVIDERS.map((p) => (
            <KeyRow
              key={p.id}
              provider={p.id}
              name={p.name}
              info={keys.find((k) => k.provider === p.id)}
            />
          ))}
          <li className="flex gap-2 py-3">
            <span className="w-32 font-medium">Ollama</span>
            <span className="text-sm text-gray-600">Local, no key needed</span>
          </li>
        </ul>
      )}
    </main>
  )
}
