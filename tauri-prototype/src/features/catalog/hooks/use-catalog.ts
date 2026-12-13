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
  const entries = visibleEntries(query.data ?? [], search, filter, sort, locale)
  return {
    entries, selected: entries.find(entry => entry.id === selection), setSelection,
    search, setSearch, filter, setFilter, sort, setSort,
    state: query.status, retry: query.refetch,
  }
}
