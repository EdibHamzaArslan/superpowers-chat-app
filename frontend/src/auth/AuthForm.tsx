import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ApiError, apiFetch } from '../api/client'
import type { User } from '../api/types'

type Props = {
  mode: 'login' | 'signup'
}

const COPY = {
  login: {
    title: 'Log in',
    path: '/api/auth/login',
    alt: { to: '/signup', text: 'Need an account? Sign up' },
  },
  signup: {
    title: 'Sign up',
    path: '/api/auth/signup',
    alt: { to: '/login', text: 'Have an account? Log in' },
  },
}

export default function AuthForm({ mode }: Props) {
  const { title, path, alt } = COPY[mode]
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const queryClient = useQueryClient()
  const navigate = useNavigate()

  const mutation = useMutation({
    mutationFn: () =>
      apiFetch<User>(path, {
        method: 'POST',
        body: JSON.stringify({ username, password }),
      }),
    onSuccess: (user) => {
      queryClient.clear()
      queryClient.setQueryData(['me'], user)
      navigate('/')
    },
  })

  function onSubmit(e: FormEvent) {
    e.preventDefault()
    mutation.mutate()
  }

  const error =
    mutation.error instanceof ApiError
      ? mutation.error.detail
      : mutation.error
        ? 'Something went wrong'
        : null

  return (
    <main className="flex min-h-screen items-center justify-center">
      <form onSubmit={onSubmit} className="w-80 space-y-4">
        <h1 className="text-2xl font-bold">{title}</h1>
        <div>
          <label htmlFor="username" className="block text-sm">
            Username
          </label>
          <input
            id="username"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            required
            autoComplete="username"
            className="w-full rounded border px-2 py-1"
          />
        </div>
        <div>
          <label htmlFor="password" className="block text-sm">
            Password
          </label>
          <input
            id="password"
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
            autoComplete={
              mode === 'login' ? 'current-password' : 'new-password'
            }
            className="w-full rounded border px-2 py-1"
          />
        </div>
        {error && (
          <p role="alert" className="text-sm text-red-600">
            {error}
          </p>
        )}
        <button
          type="submit"
          disabled={mutation.isPending}
          className="w-full rounded bg-black px-3 py-2 text-white disabled:opacity-50"
        >
          {title}
        </button>
        <Link to={alt.to} className="block text-sm underline">
          {alt.text}
        </Link>
      </form>
    </main>
  )
}
