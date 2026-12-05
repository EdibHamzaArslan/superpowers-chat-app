import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { Message } from '../api/types'
import MessageView from './MessageView'

const base: Message = {
  id: 1,
  role: 'assistant',
  content: 'Hello',
  provider: 'ollama',
  model: 'llama3.2:3b',
  citations: [],
  status: 'complete',
  created_at: '2026-12-01T00:00:00Z',
}

describe('MessageView', () => {
  it('renders a markdown code block as <code> and shows the model label', () => {
    const { container } = render(
      <MessageView message={{ ...base, content: '```js\nconst a = 1\n```' }} />,
    )
    expect(container.querySelector('pre code')).not.toBeNull()
    expect(screen.getByText('llama3.2:3b')).toBeInTheDocument()
  })

  it('shows a notice for status=error', () => {
    render(<MessageView message={{ ...base, status: 'error' }} />)
    expect(screen.getByRole('note')).toHaveTextContent(/error/i)
  })

  it('shows a notice for status=partial', () => {
    render(<MessageView message={{ ...base, status: 'partial' }} />)
    expect(screen.getByRole('note')).toHaveTextContent(/stopped|partial/i)
  })
})
