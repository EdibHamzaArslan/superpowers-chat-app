import { fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import type { ModelsEntry } from '../api/types'
import ModelPicker from './ModelPicker'

const entries: ModelsEntry[] = [
  {
    provider: 'ollama',
    available: true,
    reason: null,
    models: ['llama3.2:3b'],
    allows_custom: true,
  },
  {
    provider: 'openai',
    available: false,
    reason: 'No API key set',
    models: ['gpt-x'],
    allows_custom: true,
  },
]

describe('ModelPicker', () => {
  it('disables unavailable providers and shows the reason', () => {
    render(
      <ModelPicker
        entries={entries}
        value={{ provider: 'ollama', model: 'llama3.2:3b' }}
        onChange={() => {}}
      />,
    )
    const option = screen.getByRole('option', { name: /openai/i })
    expect(option).toBeDisabled()
    expect(option).toHaveTextContent('No API key set')
  })

  it('reveals a text input for a custom model id and emits it', () => {
    const onChange = vi.fn()
    render(
      <ModelPicker
        entries={entries}
        value={{ provider: 'ollama', model: 'llama3.2:3b' }}
        onChange={onChange}
      />,
    )
    fireEvent.change(screen.getByLabelText('Model'), {
      target: { value: '__custom__' },
    })
    const input = screen.getByLabelText('Custom model id')
    fireEvent.change(input, { target: { value: 'my-model' } })
    expect(onChange).toHaveBeenLastCalledWith({
      provider: 'ollama',
      model: 'my-model',
    })
  })
})
