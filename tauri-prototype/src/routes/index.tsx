import CatalogPage from '../features/catalog/pages/CatalogPage.tsx'

export async function resolveRoute(pathname: string) {
  if (import.meta.env.DEV && pathname === '/design-system') {
    return (await import('../design_system/DesignSystemPage.tsx')).default
  }
  return CatalogPage
}
