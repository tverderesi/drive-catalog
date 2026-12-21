import { z } from 'zod'

export const catalogPageSchema = z.object({
  hasStore: z.boolean(),
  rows: z.array(z.object({
    sourceId: z.number().int().positive(),
    drive: z.string(),
    relativePath: z.string(),
    title: z.string(),
    kind: z.enum(['video', 'episode']),
    sizeBytes: z.number().int().nonnegative(),
  })).max(50),
  hasMore: z.boolean(),
})
export const scanReceiptSchema = z.object({
  sourceId: z.number().int().positive(),
  files: z.number().int().nonnegative(),
}).nullable()

export const pageSize = 50
