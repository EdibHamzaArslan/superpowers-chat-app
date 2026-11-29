import type { ReactNode } from 'react'
import { Navigate } from 'react-router-dom'
import { useMe } from './useMe'

export default function RequireAuth({ children }: { children: ReactNode }) {
  const { data, isPending } = useMe()
  if (isPending) return null
  if (!data) return <Navigate to="/login" replace />
  return children
}
