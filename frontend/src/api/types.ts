export type User = { id: number; username: string }

export type Provider =
  | 'anthropic'
  | 'openai'
  | 'gemini'
  | 'groq'
  | 'openrouter'
  | 'huggingface'
  | 'ollama'

export type KeyInfo = { provider: Provider; last4: string; updated_at: string }

export type ModelsEntry = {
  provider: Provider
  available: boolean
  reason: string | null
  models: string[]
  allows_custom: boolean
}
