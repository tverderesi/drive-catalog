import { createRoot } from 'react-dom/client'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { resolveRoute } from './routes/index.tsx'
import { translationsReady } from './shared/i18n.ts'
import './design_system/theme.css'

const client = new QueryClient()
await translationsReady
const CatalogRoute = await resolveRoute(window.location.pathname)
createRoot(document.getElementById('root')!).render(
  <QueryClientProvider client={client}><CatalogRoute /></QueryClientProvider>,
)
