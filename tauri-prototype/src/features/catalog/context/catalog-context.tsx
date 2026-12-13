import { createContext, useContext, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { useCatalog } from '../hooks/use-catalog.ts'

const CatalogContext = createContext<ReturnType<typeof useCatalog> | undefined>(undefined)

export function CatalogProvider({ children }: { children: ReactNode }) {
  const { i18n } = useTranslation()
  const catalog = useCatalog(i18n.language)
  return <CatalogContext.Provider value={catalog}>{children}</CatalogContext.Provider>
}

export function useCatalogContext() {
  const catalog = useContext(CatalogContext)
  if (!catalog) throw new Error('Catalog provider missing')
  return catalog
}
