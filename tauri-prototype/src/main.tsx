import { createRoot } from 'react-dom/client'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { resolveRoute } from './routes/index.tsx'
import { translationsReady } from './shared/i18n.ts'
import './design_system/theme.css'
import './design_system/appearance.ts'

const client = new QueryClient()
if (import.meta.env.VITE_PARITY_CAPTURE === '1') {
  const { markNativeFrameWhenReady } = await import('./shared/parity-capture.ts')
  markNativeFrameWhenReady()
}

await translationsReady
const CatalogRoute = await resolveRoute(window.location.pathname)
createRoot(document.getElementById('root')!).render(
  <QueryClientProvider client={client}><CatalogRoute /></QueryClientProvider>,
)
