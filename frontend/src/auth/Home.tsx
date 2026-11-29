import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Link, useNavigate } from 'react-router-dom'
import { apiFetch } from '../api/client'
import { useMe } from './useMe'

export default function Home() {
  const { data: user } = useMe()
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const logout = useMutation({
    mutationFn: () => apiFetch<void>('/api/auth/logout', { method: 'POST' }),
    onSuccess: () => {
      queryClient.clear()
      queryClient.setQueryData(['me'], null)
      navigate('/login')
    },
  })

  return (
    <main className="space-y-4 p-8">
      <p>Signed in as {user?.username}</p>
      <Link to="/settings" className="block underline">
        Settings
      </Link>
      <button
        onClick={() => logout.mutate()}
        className="rounded border px-3 py-1"
      >
        Log out
      </button>
    </main>
  )
}
