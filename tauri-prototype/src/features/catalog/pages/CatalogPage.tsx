import { CatalogInspector } from '../components/catalog-inspector.tsx'
import { CatalogResults } from '../components/catalog-results.tsx'
import { CatalogSidebar } from '../components/catalog-sidebar.tsx'
import { CatalogToolbar } from '../components/catalog-toolbar.tsx'
import { CatalogProvider } from '../context/catalog-context.tsx'

export default function CatalogPage() {
  return <CatalogProvider>
    <div className="grid min-h-screen grid-cols-1 md:grid-cols-[14rem_minmax(0,1fr)]">
      <CatalogSidebar />
      <main className="min-w-0 space-y-5 p-4 md:p-8">
        <CatalogToolbar />
        <CatalogResults />
        <CatalogInspector />
      </main>
    </div>
  </CatalogProvider>
}
