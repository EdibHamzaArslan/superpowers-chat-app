import { describe, expect, it } from 'vitest'
import { parseSSE } from './sse'

describe('parseSSE', () => {
  it('parses two events in one buffer', () => {
    const { events, rest } = parseSSE(
      'event: token\ndata: {"text":"a"}\n\nevent: token\ndata: {"text":"b"}\n\n',
    )
    expect(events).toEqual([
      { event: 'token', data: { text: 'a' } },
      { event: 'token', data: { text: 'b' } },
    ])
    expect(rest).toBe('')
  })

  it('carries an event split across two calls', () => {
    const first = parseSSE('event: token\ndata: {"te')
    expect(first.events).toEqual([])
    const second = parseSSE(first.rest + 'xt":"hi"}\n\n')
    expect(second.events).toEqual([{ event: 'token', data: { text: 'hi' } }])
    expect(second.rest).toBe('')
  })

  it('handles CRLF line endings', () => {
    const { events, rest } = parseSSE(
      'event: done\r\ndata: {"message_id":1,"title":null}\r\n\r\n',
    )
    expect(events).toEqual([
      { event: 'done', data: { message_id: 1, title: null } },
    ])
    expect(rest).toBe('')
  })
})
