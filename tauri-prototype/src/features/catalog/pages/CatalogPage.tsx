import { CatalogLibrary } from '../components/catalog-library.tsx'
import { CatalogProvider } from '../context/catalog-context.tsx'

export default function CatalogPage() {
  return <CatalogProvider><CatalogLibrary /></CatalogProvider>
}
