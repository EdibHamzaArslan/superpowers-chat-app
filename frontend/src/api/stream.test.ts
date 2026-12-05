import { afterEach, describe, expect, it, vi } from 'vitest'
import { streamMessage } from './stream'

afterEach(() => {
  vi.unstubAllGlobals()
})

const body = { content: 'hi', provider: 'ollama' as const, model: 'm' }

function handlers() {
  const calls: unknown[][] = []
  return {
    calls,
    h: {
      onCitations: (c: unknown) => calls.push(['citations', c]),
      onToken: (t: string) => calls.push(['token', t]),
      onDone: (d: unknown) => calls.push(['done', d]),
      onError: (m: string) => calls.push(['error', m]),
    },
  }
}

describe('streamMessage', () => {
  it('dispatches events in order, even when chunks split an event', async () => {
    const text =
      'event: citations\ndata: {"citations":[{"n":1,"document_id":2,"chunk_id":3,"label":"a.pdf"}]}\n\n' +
      'event: token\ndata: {"text":"Hel"}\n\n' +
      'event: token\ndata: {"text":"lo"}\n\n' +
      'event: done\ndata: {"message_id":7,"title":"T"}\n\n'
    const enc = new TextEncoder()
    const cut = 40
    const stream = new ReadableStream({
      start(c) {
        c.enqueue(enc.encode(text.slice(0, cut)))
        c.enqueue(enc.encode(text.slice(cut)))
        c.close()
      },
    })
    const fetchMock = vi.fn(async () => new Response(stream, { status: 200 }))
    vi.stubGlobal('fetch', fetchMock)
    const { calls, h } = handlers()
    await streamMessage(5, body, h)
    expect(fetchMock.mock.calls[0]).toEqual([
      '/api/chats/5/messages',
      expect.objectContaining({ method: 'POST' }),
    ])
    expect(calls).toEqual([
      ['citations', [{ n: 1, document_id: 2, chunk_id: 3, label: 'a.pdf' }]],
      ['token', 'Hel'],
      ['token', 'lo'],
      ['done', { message_id: 7, title: 'T' }],
    ])
  })

  it('reports the detail of a non-2xx response via onError', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(
        async () =>
          new Response(
            JSON.stringify({
              detail: 'No API key for openai. Add one in Settings.',
            }),
            { status: 400 },
          ),
      ),
    )
    const { calls, h } = handlers()
    await streamMessage(5, { ...body, provider: 'openai' }, h)
    expect(calls).toEqual([
      ['error', 'No API key for openai. Add one in Settings.'],
    ])
  })

  it('maps an error event to onError', async () => {
    const text = 'event: error\ndata: {"message":"boom","message_id":9}\n\n'
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => new Response(text, { status: 200 })),
    )
    const { calls, h } = handlers()
    await streamMessage(5, body, h)
    expect(calls).toEqual([['error', 'boom']])
  })
})
