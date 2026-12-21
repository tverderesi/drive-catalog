import { invoke } from '@tauri-apps/api/core'
import { catalogPageSchema, scanReceiptSchema } from '../entities/catalog.ts'

export async function browse(query: string, offset: number) {
  return catalogPageSchema.parse(await invoke('browse_fresh_catalog', { query, offset }))
}

export async function chooseAndScan() {
  try {
    return scanReceiptSchema.parse(await invoke('choose_and_scan_fresh_catalog'))
  } catch (error) {
    throw new Error(error === 'source_exists' ? 'source_exists' : 'scan_failed')
  }
}
