import { FreshCatalogWorkspace } from '../components/fresh-catalog-workspace.tsx'
import { FreshCatalogProvider } from '../context/fresh-catalog-context.tsx'

export default function FreshCatalogPage() {
  return <FreshCatalogProvider><FreshCatalogWorkspace /></FreshCatalogProvider>
}
