import { isTauri } from '@tauri-apps/api/core'
import CatalogPage from '../features/catalog/pages/CatalogPage.tsx'

export async function resolveRoute(pathname: string) {
  if (import.meta.env.DEV && pathname === '/design-system') {
    return (await import('../design_system/DesignSystemPage.tsx')).default
  }
  // Explicit development route for browser tests that exercise fixture IPC.
  if (import.meta.env.DEV && pathname === '/fixture-catalog') return CatalogPage
  if (import.meta.env.VITE_PARITY_CAPTURE !== '1' && isTauri()) {
    return (await import('../features/fresh_catalog/pages/FreshCatalogPage.tsx')).default
  }
  return CatalogPage
}
