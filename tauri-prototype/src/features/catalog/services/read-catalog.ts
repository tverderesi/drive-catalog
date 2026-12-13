import { readCatalogPayload } from '../../../shared/catalog-transport.ts'
import { catalogSchema } from '../entities/catalog.ts'

export async function readCatalog() {
  return catalogSchema.parse(await readCatalogPayload())
}
