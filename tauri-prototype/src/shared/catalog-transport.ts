import { invoke, isTauri } from '@tauri-apps/api/core'

export async function readCatalogPayload(): Promise<unknown> {
  if (isTauri()) return invoke<unknown>('read_fixture_catalog')
  if (import.meta.env.DEV) return (await import('../../fixtures/catalog.json')).default
  throw new Error('Desktop runtime unavailable')
}

export async function readOrganizedInventoryPayload(): Promise<unknown> {
  if (isTauri()) return invoke<unknown>('read_fixture_organized_inventory')
  if (import.meta.env.DEV) return (await import('../../fixtures/organized-inventory.json')).default
  throw new Error('Desktop runtime unavailable')
}

export async function readDuplicateInventoryPayload(): Promise<unknown> {
  if (isTauri()) return invoke<unknown>('read_fixture_duplicate_inventory')
  if (import.meta.env.DEV) return (await import('../../fixtures/duplicate-inventory.json')).default
  throw new Error('Desktop runtime unavailable')
}
