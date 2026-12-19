import { readCatalogPayload, readDuplicateInventoryPayload, readOrganizedInventoryPayload } from '../../../shared/catalog-transport.ts'
import { duplicateInventorySchema } from '../entities/duplicate-inventory.ts'
import { catalogSchema } from '../entities/catalog.ts'
import { organizedInventorySchema } from '../entities/organized-inventory.ts'

export async function readCatalog() {
  return catalogSchema.parse(await readCatalogPayload())
}

export async function readOrganizedInventory() {
  return organizedInventorySchema.parse(await readOrganizedInventoryPayload())
}

export async function readDuplicateInventory() {
  return duplicateInventorySchema.parse(await readDuplicateInventoryPayload())
}
