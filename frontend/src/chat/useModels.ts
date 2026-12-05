import { useQuery } from '@tanstack/react-query'
import { apiFetch } from '../api/client'
import type { ModelsEntry } from '../api/types'

export function useModels() {
  return useQuery({
    queryKey: ['models'],
    queryFn: () => apiFetch<ModelsEntry[]>('/api/models'),
  })
}
