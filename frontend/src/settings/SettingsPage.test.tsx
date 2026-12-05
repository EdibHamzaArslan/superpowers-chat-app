import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import App from '../App'

function json(status: number, body: unknown) {
  return new Response(JSON.stringify(body), { status })
}

function renderSettings() {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  })
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={['/settings']}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('SettingsPage', () => {
  it('saves a key and shows only the masked last4', async () => {
    let saved = false
    const fetchMock = vi.fn(async (path: string, init?: RequestInit) => {
      if (path === '/api/auth/me')
        return json(200, { id: 1, username: 'alice' })
      if (path === '/api/keys/groq' && init?.method === 'PUT') {
        saved = true
        return json(200, {
          provider: 'groq',
          last4: 'abcd',
          updated_at: '2026-11-29T00:00:00Z',
        })
      }
      if (path === '/api/keys') {
        return json(
          200,
          saved ? [{ provider: 'groq', last4: 'abcd', updated_at: 'x' }] : [],
        )
      }
      return json(404, { detail: 'Not found' })
    })
    vi.stubGlobal('fetch', fetchMock)
    renderSettings()

    const input = await screen.findByLabelText('Groq API key')
    fireEvent.change(input, { target: { value: 'gsk_secret_abcd' } })
    fireEvent.click(screen.getByRole('button', { name: 'Save Groq key' }))

    expect(await screen.findByText('••••abcd')).toBeInTheDocument()
    const put = fetchMock.mock.calls.find(([p]) => p === '/api/keys/groq')!
    expect(put[1]?.method).toBe('PUT')
    expect(JSON.parse(put[1]?.body as string)).toEqual({
      key: 'gsk_secret_abcd',
    })
    expect(document.body.innerHTML).not.toContain('gsk_secret_abcd')
    expect(
      (screen.getByLabelText('Groq API key') as HTMLInputElement).value,
    ).toBe('')
  })
})

describe('SettingsPage load failure', () => {
  it('shows an error instead of "Not set" when keys fail to load', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async (path: string) =>
        path === '/api/auth/me'
          ? json(200, { id: 1, username: 'alice' })
          : json(500, { detail: 'Server exploded' }),
      ),
    )
    renderSettings()
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Server exploded',
    )
    expect(screen.queryByText('Not set')).not.toBeInTheDocument()
  })
})

describe('logout', () => {
  it('drops cached keys', async () => {
    let loggedOut = false
    const fetchMock = vi.fn(async (path: string) => {
      if (path === '/api/auth/logout') {
        loggedOut = true
        return new Response(null, { status: 204 })
      }
      if (path === '/api/auth/me') {
        return loggedOut
          ? json(401, { detail: 'Not authenticated' })
          : json(200, { id: 1, username: 'alice' })
      }
      return json(200, [{ provider: 'groq', last4: 'abcd', updated_at: 'x' }])
    })
    vi.stubGlobal('fetch', fetchMock)
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    })
    render(
      <QueryClientProvider client={client}>
        <MemoryRouter initialEntries={['/settings']}>
          <App />
        </MemoryRouter>
      </QueryClientProvider>,
    )
    expect(await screen.findByText('••••abcd')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('link', { name: 'Back' }))
    fireEvent.click(await screen.findByRole('button', { name: /alice/ }))
    fireEvent.click(screen.getByRole('button', { name: 'Log out' }))
    await screen.findByRole('heading', { name: 'Log in' })
    expect(client.getQueryData(['keys'])).toBeUndefined()
  })
})
