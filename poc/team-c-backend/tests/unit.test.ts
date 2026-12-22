import { contentionDelay } from '../src/contention.js';
import { describe, it, expect } from 'vitest';
import { correlation } from '../src/http.js';
import { documentSchema, payloadHash, processDocument, retryDelay } from '../src/processing.js';

describe('document processing and policy', () => {
  it('counts UTF-8 text, words and lines consistently', async () => {
    expect(await processDocument({ name: 'vi.txt', text: 'Xin chào\nworld' }, 500, false)).toMatchObject({ characters: 14, words: 3, lines: 2, bytes: 15 });
  });
  it('has stable normalized payload fingerprints', () => {
    const a = documentSchema.parse({ name: 'a', text: 'abc' });
    const b = documentSchema.parse({ text: 'abc', name: 'a' });
    expect(payloadHash(a)).toBe(payloadHash(b));
    expect(payloadHash(a)).not.toBe(payloadHash({ ...a, text: 'different' }));
  });
  it('rejects unknown fields, oversized and empty documents', () => {
    expect(() => documentSchema.parse({ name: 'x', text: '', url: 'https://example.org' })).toThrow();
    expect(() => documentSchema.parse({ name: 'x', text: 'x'.repeat(64001) })).toThrow();
  });
  it('uses exponential bounded backoff', () => {
    expect([1,2,3].map(n => retryDelay(n, 1000))).toEqual([1000,2000,4000]);
    expect(retryDelay(10, 60000)).toBe(300000);
  });
  it('bounds contention delay independently of processing retry policy', () => {
    expect([1,2,3].map(n => contentionDelay(n, 300))).toEqual([300,600,1200]);
    expect(contentionDelay(10, 1000)).toBe(10000);
  });
  it('cancels timed-out work', async () => {
    await expect(processDocument({ name: 'x', text: 'x', testHook: 'timeout' }, 50, true)).rejects.toThrow();
  });
  it('does not activate test hooks in production mode', async () => {
    await expect(processDocument({ name: 'x', text: 'x', testHook: 'fail' }, 50, false)).resolves.toHaveProperty('words', 1);
  });
  it('propagates safe trace IDs and replaces invalid ones', () => {
    expect(correlation('trace-123')).toBe('trace-123');
    expect(correlation('bad\nvalue')).toMatch(/^[a-f0-9-]{36}$/);
  });
});
