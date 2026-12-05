import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import App from '../App'

function json(status: number, body: unknown) {
  return new Response(JSON.stringify(body), { status })
}

function renderLogin() {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  })
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={['/login']}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

function submit() {
  fireEvent.change(screen.getByLabelText('Username'), {
    target: { value: 'alice' },
  })
  fireEvent.change(screen.getByLabelText('Password'), {
    target: { value: 'password123' },
  })
  fireEvent.click(screen.getByRole('button', { name: 'Log in' }))
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('LoginPage', () => {
  it('shows the server error on 401', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async (path: string) =>
        path === '/api/auth/me'
          ? json(401, { detail: 'Not authenticated' })
          : json(401, { detail: 'Invalid username or password' }),
      ),
    )
    renderLogin()
    submit()
    expect(
      await screen.findByText('Invalid username or password'),
    ).toBeInTheDocument()
  })

  it('navigates to / on success', async () => {
    let loggedIn = false
    vi.stubGlobal(
      'fetch',
      vi.fn(async (path: string) => {
        if (path === '/api/auth/me') {
          return loggedIn
            ? json(200, { id: 1, username: 'alice' })
            : json(401, { detail: 'Not authenticated' })
        }
        if (path === '/api/auth/login') {
          loggedIn = true
          return json(200, { id: 1, username: 'alice' })
        }
        return json(200, [])
      }),
    )
    renderLogin()
    submit()
    expect(
      await screen.findByRole('link', { name: '+ New chat' }),
    ).toBeInTheDocument()
  })
})
