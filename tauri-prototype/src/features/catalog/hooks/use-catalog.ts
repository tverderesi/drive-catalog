import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { visibleEntries, type Filter, type Sort } from '../entities/catalog.ts'
import { readCatalog } from '../services/read-catalog.ts'

export function useCatalog(locale: string) {
  const query = useQuery({ queryKey: ['prototype-catalog'], queryFn: readCatalog, staleTime: Infinity, retry: false })
  const [search, setSearch] = useState('')
  const [filter, setFilter] = useState<Filter>('all')
  const [sort, setSort] = useState<Sort>('title')
  const [selection, setSelection] = useState<string>()
  const [reveal, setReveal] = useState<{ id: string }>()
  const inventory = query.data ?? []
  const entries = visibleEntries(inventory, search, filter, sort, locale)

  function revealEntry(id: string) {
    setSearch('')
    setFilter('all')
    setSelection(id)
    setReveal({ id })
  }

  return {
    inventory, reveal, revealEntry,
    entries, selected: entries.find(entry => entry.id === selection), setSelection,
    search, setSearch, filter, setFilter, sort, setSort,
    state: query.status, retry: query.refetch,
  }
}
