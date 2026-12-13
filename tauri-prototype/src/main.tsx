import { createRoot } from 'react-dom/client'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import CatalogRoute from './routes/index.tsx'
import { translationsReady } from './shared/i18n.ts'
import './style.css'

const client = new QueryClient()
await translationsReady
createRoot(document.getElementById('root')!).render(
  <QueryClientProvider client={client}><CatalogRoute /></QueryClientProvider>,
)
