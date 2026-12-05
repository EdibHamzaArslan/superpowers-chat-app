import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { Message } from '../api/types'
import MessageList from './MessageList'

const msg = (id: number, role: Message['role'], content: string): Message => ({
  id,
  role,
  content,
  provider: null,
  model: null,
  citations: [],
  status: 'complete',
  created_at: '2026-12-01T00:00:00Z',
})

describe('MessageList', () => {
  it('shows the pending user message once when a refetch already contains it', () => {
    render(
      <MessageList
        messages={[msg(1, 'user', 'old q'), msg(2, 'user', 'new q')]}
        pending={{ content: 'new q', text: 'par', model: 'm', baseCount: 1 }}
      />,
    )
    expect(screen.getAllByText('new q')).toHaveLength(1)
    expect(screen.getByText('old q')).toBeInTheDocument()
  })
})
