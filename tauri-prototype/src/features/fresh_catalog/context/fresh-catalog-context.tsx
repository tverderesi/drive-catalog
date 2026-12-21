import { createContext, useContext, type ReactNode } from 'react'
import { useCatalog } from '../hooks/use-catalog.ts'

const FreshCatalogContext = createContext<ReturnType<typeof useCatalog> | null>(null)

export function FreshCatalogProvider({ children }: { children: ReactNode }) {
  return <FreshCatalogContext.Provider value={useCatalog()}>{children}</FreshCatalogContext.Provider>
}

export function useFreshCatalogContext() {
  const catalog = useContext(FreshCatalogContext)
  if (!catalog) throw new Error('FreshCatalogProvider is required')
  return catalog
}
