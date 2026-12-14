import { CatalogWorkspace } from '../components/catalog-workspace.tsx'
import { CatalogProvider } from '../context/catalog-context.tsx'

export default function CatalogPage() {
  return <CatalogProvider><CatalogWorkspace /></CatalogProvider>
}
