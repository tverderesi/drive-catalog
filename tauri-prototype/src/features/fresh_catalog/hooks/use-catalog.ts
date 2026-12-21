import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { pageSize } from '../entities/catalog.ts'
import { browse, chooseAndScan } from '../services/desktop.ts'

const catalogKey = ['fresh-catalog'] as const

export function useCatalog() {
  const client = useQueryClient()
  const [view, setView] = useState({ term: '', offset: 0 })
  const result = useQuery({
    queryKey: [...catalogKey, view.term, view.offset],
    queryFn: () => browse(view.term, view.offset),
    retry: false,
  })
  const scan = useMutation({
    mutationFn: chooseAndScan,
    onSuccess: async receipt => {
      if (!receipt) return
      setView({ term: '', offset: 0 })
      await client.invalidateQueries({ queryKey: catalogKey })
    },
  })
  return {
    result, scan, view,
    search: (term: string) => setView({ term: term.trim(), offset: 0 }),
    shiftPage: (direction: -1 | 1) => setView(old => ({ ...old, offset: Math.max(0, old.offset + direction * pageSize) })),
  }
}
