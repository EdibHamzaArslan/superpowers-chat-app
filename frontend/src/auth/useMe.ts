import { useQuery } from '@tanstack/react-query'
import { ApiError, apiFetch } from '../api/client'
import type { User } from '../api/types'

export function useMe() {
  return useQuery({
    queryKey: ['me'],
    queryFn: async (): Promise<User | null> => {
      try {
        return await apiFetch<User>('/api/auth/me')
      } catch (e) {
        if (e instanceof ApiError && e.status === 401) return null
        throw e
      }
    },
  })
}
