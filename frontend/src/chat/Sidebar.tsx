import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, NavLink, useNavigate } from 'react-router-dom'
import { apiFetch } from '../api/client'
import type { ChatSummary } from '../api/types'
import { useMe } from '../auth/useMe'

const GROUPS = ['Today', 'Yesterday', 'Previous 7 days', 'Older'] as const

function groupOf(updatedAt: string, now = new Date()): (typeof GROUPS)[number] {
  const startOfToday = new Date(
    now.getFullYear(),
    now.getMonth(),
    now.getDate(),
  )
  const day = 24 * 60 * 60 * 1000
  const t = new Date(updatedAt).getTime()
  if (t >= startOfToday.getTime()) return 'Today'
  if (t >= startOfToday.getTime() - day) return 'Yesterday'
  if (t >= startOfToday.getTime() - 7 * day) return 'Previous 7 days'
  return 'Older'
}

export default function Sidebar() {
  const { data: chats } = useQuery({
    queryKey: ['chats'],
    queryFn: () => apiFetch<ChatSummary[]>('/api/chats'),
  })
  const { data: user } = useMe()
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const [menu, setMenu] = useState(false)
  const logout = useMutation({
    mutationFn: () => apiFetch<void>('/api/auth/logout', { method: 'POST' }),
    onSuccess: () => {
      queryClient.clear()
      queryClient.setQueryData(['me'], null)
      navigate('/login')
    },
  })

  const grouped = GROUPS.map((g) => ({
    name: g,
    chats: (chats ?? []).filter((c) => groupOf(c.updated_at) === g),
  })).filter((g) => g.chats.length > 0)

  return (
    <aside className="flex w-64 shrink-0 flex-col border-r bg-gray-50">
      <Link
        to="/"
        className="m-3 rounded border bg-white px-3 py-2 text-center font-medium"
      >
        + New chat
      </Link>
      <nav className="flex-1 space-y-3 overflow-y-auto px-3">
        {grouped.map((g) => (
          <section key={g.name}>
            <h2 className="mb-1 text-xs font-semibold text-gray-500">
              {g.name}
            </h2>
            <ul>
              {g.chats.map((c) => (
                <li key={c.id}>
                  <NavLink
                    to={`/c/${c.id}`}
                    className={({ isActive }) =>
                      `block truncate rounded px-2 py-1 text-sm ${isActive ? 'bg-gray-200' : 'hover:bg-gray-100'}`
                    }
                  >
                    {c.title ?? 'New chat'}
                  </NavLink>
                </li>
              ))}
            </ul>
          </section>
        ))}
      </nav>
      <div className="relative border-t p-3">
        {menu && (
          <div className="absolute right-3 bottom-14 left-3 space-y-1 rounded border bg-white p-1 shadow">
            <Link
              to="/settings"
              className="block rounded px-2 py-1 hover:bg-gray-100"
            >
              Settings
            </Link>
            <button
              onClick={() => logout.mutate()}
              className="block w-full rounded px-2 py-1 text-left hover:bg-gray-100"
            >
              Log out
            </button>
          </div>
        )}
        <button
          onClick={() => setMenu((m) => !m)}
          className="w-full truncate text-left"
        >
          {user?.username} ▾
        </button>
      </div>
    </aside>
  )
}
