import { parseSSE } from './sse'
import type { Citation, Provider } from './types'

export type StreamHandlers = {
  onCitations?(c: Citation[]): void
  onToken(t: string): void
  onDone(d: { message_id: number; title: string | null }): void
  onError(message: string): void
}

export async function streamMessage(
  chatId: number,
  body: { content: string; provider: Provider; model: string },
  handlers: StreamHandlers,
  signal?: AbortSignal,
): Promise<void> {
  try {
    const res = await fetch(`/api/chats/${chatId}/messages`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
      credentials: 'same-origin',
      signal,
    })
    if (!res.ok || !res.body) {
      const err: unknown = await res.json().catch(() => null)
      const detail = (err as { detail?: unknown } | null)?.detail
      handlers.onError(
        typeof detail === 'string'
          ? detail
          : res.statusText || `Request failed (${res.status})`,
      )
      return
    }
    const reader = res.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''
    for (;;) {
      const { value, done } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })
      const parsed = parseSSE(buffer)
      buffer = parsed.rest
      for (const { event, data } of parsed.events) {
        const d = data as Record<string, unknown>
        if (event === 'citations') {
          handlers.onCitations?.(d.citations as Citation[])
        } else if (event === 'token') {
          handlers.onToken(d.text as string)
        } else if (event === 'done') {
          handlers.onDone(d as { message_id: number; title: string | null })
        } else if (event === 'error') {
          handlers.onError(d.message as string)
        }
      }
    }
  } catch (e) {
    if (e instanceof DOMException && e.name === 'AbortError') return
    handlers.onError('Connection lost. Please try again.')
  }
}
