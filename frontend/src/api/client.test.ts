import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, apiFetch } from './client'

function mockFetch(status: number, body?: unknown) {
  const fn = vi.fn(
    async () =>
      new Response(body === undefined ? null : JSON.stringify(body), {
        status,
      }),
  )
  vi.stubGlobal('fetch', fn)
  return fn
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('apiFetch', () => {
  it('throws ApiError with status and string detail', async () => {
    mockFetch(409, { detail: 'Username taken' })
    const err = await apiFetch('/api/auth/signup').catch((e: unknown) => e)
    expect(err).toBeInstanceOf(ApiError)
    expect((err as ApiError).status).toBe(409)
    expect((err as ApiError).detail).toBe('Username taken')
  })

  it('extracts detail[0].msg from a 422 list', async () => {
    mockFetch(422, { detail: [{ msg: 'String too short' }] })
    const err = await apiFetch('/api/auth/signup').catch((e: unknown) => e)
    expect((err as ApiError).status).toBe(422)
    expect((err as ApiError).detail).toBe('String too short')
  })

  it('falls back to a status message for a non-JSON error body', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(
        async () =>
          new Response('Bad Gateway', { status: 502, statusText: '' }),
      ),
    )
    const err = await apiFetch('/api/x').catch((e: unknown) => e)
    expect(err).toBeInstanceOf(ApiError)
    expect((err as ApiError).status).toBe(502)
    expect((err as ApiError).detail).toBe('Request failed (502)')
  })

  it('returns undefined on 204', async () => {
    mockFetch(204)
    await expect(apiFetch('/api/auth/logout')).resolves.toBeUndefined()
  })

  it('sends JSON content type only when a body is present', async () => {
    const fn = mockFetch(200, { ok: true })
    await apiFetch('/api/x')
    await apiFetch('/api/x', { method: 'POST', body: '{}' })
    const first = (fn.mock.calls[0] as unknown[])[1] as RequestInit
    const second = (fn.mock.calls[1] as unknown[])[1] as RequestInit
    expect(new Headers(first.headers).has('Content-Type')).toBe(false)
    expect(new Headers(second.headers).get('Content-Type')).toBe(
      'application/json',
    )
    expect(second.credentials).toBe('same-origin')
  })
})
