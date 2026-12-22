import { createHash } from 'node:crypto';
import { z } from 'zod';
import { setTimeout as delay } from 'node:timers/promises';

export const documentSchema = z.object({
  name: z.string().min(1).max(255),
  text: z.string().min(1).max(64000),
  testHook: z.enum(['fail', 'timeout', 'crash-before-commit', 'crash-after-commit', 'delay', 'crash-after-contention-schedule', 'relay-crash-after-publish']).optional(),
  delayMs: z.number().int().min(0).max(30000).optional(),
}).strict();
export type Document = z.infer<typeof documentSchema>;
export function payloadHash(doc: Document) { return createHash('sha256').update(JSON.stringify(doc)).digest('hex'); }
export function retryDelay(attempt: number, base: number) { return Math.min(base * 2 ** (attempt - 1), 300000); }
export async function processDocument(doc: Document, timeoutMs: number, hooks: boolean) {
  const signal = AbortSignal.timeout(timeoutMs);
  if (hooks && (doc.testHook === 'timeout' || doc.testHook === 'delay')) {
    await delay(doc.testHook === 'timeout' ? timeoutMs + 1000 : doc.delayMs ?? 1000, undefined, { signal });
  }
  signal.throwIfAborted();
  if (hooks && doc.testHook === 'fail') throw new Error('Deterministic processing failure');
  // Bounded, inline UTF-8 plain text; no network fetch, OCR or external side effect.
  return {
    name: doc.name, characters: [...doc.text].length,
    words: doc.text.trim().split(/\s+/u).filter(Boolean).length,
    lines: doc.text.split(/\r?\n/u).length,
    bytes: Buffer.byteLength(doc.text, 'utf8'),
    sha256: createHash('sha256').update(doc.text).digest('hex'),
  };
}
