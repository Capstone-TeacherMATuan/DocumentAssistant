import pg from 'pg';
import { drizzle } from 'drizzle-orm/node-postgres';
import { sql } from 'drizzle-orm';
import { config } from './config.js';
import type { Document } from './processing.js';

export const pool = new pg.Pool({ connectionString: config.databaseUrl, max: 10, connectionTimeoutMillis: 3000, query_timeout: 10000 });
export const db = drizzle(pool);
export { sql };
export type Job = {
  id: string; idempotency_key: string; payload_hash: string; correlation_id: string;
  document: Document;
  status: string; attempts: number; max_attempts: number; hook_fired: boolean; last_error: string | null;
};
