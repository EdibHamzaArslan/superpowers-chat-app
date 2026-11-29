import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import App from './App'

function renderAt(path: string) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  })
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('App', () => {
  it('redirects unauthenticated / to the login page', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(
        async () =>
          new Response(JSON.stringify({ detail: 'Not authenticated' }), {
            status: 401,
          }),
      ),
    )
    renderAt('/')
    expect(
      await screen.findByRole('button', { name: 'Log in' }),
    ).toBeInTheDocument()
  })

  it('shows the signed-in user at /', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(
        async () =>
          new Response(JSON.stringify({ id: 1, username: 'alice' }), {
            status: 200,
          }),
      ),
    )
    renderAt('/')
    expect(await screen.findByText('Signed in as alice')).toBeInTheDocument()
  })
})
