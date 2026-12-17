import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { catalogDriveLabels, episodeKey, projectForDrive, visibleEntries, type CatalogView, type Filter, type Sort } from '../entities/catalog.ts'
import { readCatalog } from '../services/read-catalog.ts'

export function useCatalog(locale: string) {
  const query = useQuery({ queryKey: ['prototype-catalog'], queryFn: readCatalog, staleTime: Infinity, retry: false })
  const [search, setSearch] = useState('')
  const [filter, setFilter] = useState<Filter>('all')
  const [driveFilter, setDrive] = useState('')
  const [view, setView] = useState<CatalogView>('covers')
  const [sort, setSort] = useState<Sort>('title')
  const [selection, setCover] = useState<string>()
  const [seasonFilter, setSeason] = useState<number>()
  const [episodeSelection, setEpisodeSelection] = useState<string>()
  const [reveal, setReveal] = useState<{ id: string }>()
  const inventory = query.data ?? []
  const entries = visibleEntries(projectForDrive(inventory, driveFilter), search, filter, sort, locale)
  const selected = entries.find(entry => entry.id === selection)
  const selectedEpisode = selected?.kind === 'show' ? selected.episodes.find(row => episodeKey(row) === episodeSelection) : undefined

  function setSeasonFilter(season?: number) {
    setSeason(season)
    setEpisodeSelection(undefined)
  }

  function setDriveFilter(drive: string) {
    if (drive === driveFilter) return
    setSeasonFilter(undefined)
    setDrive(drive)
  }

  function setSelection(id?: string) {
    setSeasonFilter(undefined)
    setCover(id)
  }

  function revealEntry(id: string) {
    setSearch('')
    setFilter('all')
    setDriveFilter('')
    setSelection(id)
    setReveal({ id })
  }

  return {
    inventory, driveLabels: catalogDriveLabels(inventory), reveal, revealEntry, driveFilter, setDriveFilter,
    entries, selected, selectedEpisode, setEpisodeSelection, setSelection, seasonFilter, setSeasonFilter,
    search, setSearch, filter, setFilter, sort, setSort, view, setView,
    state: query.status, retry: query.refetch,
  }
}
