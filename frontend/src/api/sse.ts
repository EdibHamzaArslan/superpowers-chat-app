export type SSEEvent = { event: string; data: unknown }

/** Parse complete SSE events out of `buffer`; the unfinished tail is returned as `rest`. */
export function parseSSE(buffer: string): {
  events: SSEEvent[]
  rest: string
} {
  const parts = buffer.replace(/\r\n/g, '\n').split('\n\n')
  const rest = parts.pop() ?? ''
  const events: SSEEvent[] = []
  for (const part of parts) {
    let event = 'message'
    const data: string[] = []
    for (const line of part.split('\n')) {
      if (line.startsWith('event:')) event = line.slice(6).trim()
      else if (line.startsWith('data:')) data.push(line.slice(5).trimStart())
    }
    if (data.length === 0) continue
    try {
      events.push({ event, data: JSON.parse(data.join('\n')) })
    } catch {
      // ignore a malformed event
    }
  }
  return { events, rest }
}
