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

export type Citation = {
  n: number
  document_id: number
  chunk_id: number
  label: string
}

export type MessageStatus = 'complete' | 'partial' | 'error'

export type Message = {
  id: number
  role: 'user' | 'assistant'
  content: string
  provider: string | null
  model: string | null
  citations: Citation[]
  status: MessageStatus
  created_at: string
}

export type ChatSummary = {
  id: number
  title: string | null
  updated_at: string
}

export type ChatDetail = ChatSummary & {
  system_prompt: string | null
  last_provider: string | null
  last_model: string | null
  messages: Message[]
  documents: unknown[]
}
