import { z } from 'zod';

export const config = {
  databaseUrl: process.env.DATABASE_URL ?? 'postgres://c01:c01-local-only@localhost:57432/c01',
  amqpUrl: process.env.AMQP_URL ?? 'amqp://c01:c01-local-only@localhost:57772',
  port: z.coerce.number().int().positive().parse(process.env.PORT ?? 3000),
  maxAttempts: z.coerce.number().int().min(1).max(10).parse(process.env.MAX_ATTEMPTS ?? 3),
  retryBaseMs: z.coerce.number().int().min(10).max(60000).parse(process.env.RETRY_BASE_MS ?? 1000),
  timeoutMs: z.coerce.number().int().min(50).max(60000).parse(process.env.PROCESSING_TIMEOUT_MS ?? 2000),
  contentionMaxRetries: z.coerce.number().int().min(1).max(10).parse(process.env.CONTENTION_MAX_RETRIES ?? 3),
  contentionBaseMs: z.coerce.number().int().min(100).max(10000).parse(process.env.CONTENTION_RETRY_BASE_MS ?? 1000),
  contentionPollMs: z.coerce.number().int().min(100).max(60000).parse(process.env.CONTENTION_POLL_MS ?? 1000),
  testHooks: process.env.TEST_HOOKS === 'true',
};
export const WORK = 'c01.work';
export const DLQ = 'c01.dlq';
