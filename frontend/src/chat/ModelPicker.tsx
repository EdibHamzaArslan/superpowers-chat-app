import { useState } from 'react'
import type { ModelsEntry, Provider } from '../api/types'

export type Selection = { provider: Provider; model: string }

const NAMES: Record<Provider, string> = {
  anthropic: 'Claude',
  openai: 'OpenAI',
  gemini: 'Gemini',
  groq: 'Groq',
  openrouter: 'OpenRouter',
  huggingface: 'Hugging Face',
  ollama: 'Ollama',
}

const CUSTOM = '__custom__'

export default function ModelPicker({
  entries,
  value,
  onChange,
}: {
  entries: ModelsEntry[]
  value: Selection
  onChange(v: Selection): void
}) {
  const entry = entries.find((e) => e.provider === value.provider)
  const models = entry?.models ?? []
  const [custom, setCustom] = useState(
    value.model !== '' && !models.includes(value.model),
  )
  const showCustom = custom || models.length === 0

  return (
    <div className="flex items-center gap-2">
      <select
        aria-label="Provider"
        value={value.provider}
        onChange={(e) => {
          const next = entries.find((x) => x.provider === e.target.value)
          if (!next) return
          setCustom(next.models.length === 0)
          onChange({ provider: next.provider, model: next.models[0] ?? '' })
        }}
        className="rounded border px-2 py-1"
      >
        {entries.map((e) => (
          <option key={e.provider} value={e.provider} disabled={!e.available}>
            {NAMES[e.provider]}
            {!e.available && e.reason ? ` — ${e.reason}` : ''}
          </option>
        ))}
      </select>
      <select
        aria-label="Model"
        value={showCustom ? CUSTOM : value.model}
        onChange={(e) => {
          if (e.target.value === CUSTOM) {
            setCustom(true)
          } else {
            setCustom(false)
            onChange({ provider: value.provider, model: e.target.value })
          }
        }}
        className="rounded border px-2 py-1"
      >
        {models.map((m) => (
          <option key={m} value={m}>
            {m}
          </option>
        ))}
        <option value={CUSTOM}>Custom model id…</option>
      </select>
      {showCustom && (
        <input
          aria-label="Custom model id"
          value={value.model}
          onChange={(e) =>
            onChange({ provider: value.provider, model: e.target.value })
          }
          placeholder="model id"
          className="rounded border px-2 py-1"
        />
      )}
    </div>
  )
}
