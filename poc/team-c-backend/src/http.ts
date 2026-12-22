import express, { type ErrorRequestHandler } from 'express';
import { randomUUID } from 'node:crypto';
import pino from 'pino';
import { ZodError } from 'zod';

export const log = pino({ base: { service: process.env.SERVICE_NAME ?? process.argv[1]?.split(/[\\/]/).pop() } });
export function correlation(value: unknown): string {
  return typeof value === 'string' && /^[a-zA-Z0-9._:-]{1,128}$/.test(value) ? value : randomUUID();
}
export function appBase() {
  const app = express();
  app.disable('x-powered-by');
  app.use((req, res, next) => {
    const id = correlation(req.header('x-correlation-id'));
    res.locals.correlationId = id;
    res.setHeader('x-correlation-id', id);
    res.on('finish', () => log.info({ correlationId: id, method: req.method, path: req.path, status: res.statusCode }, 'request'));
    next();
  });
  app.use(express.json({ limit: '128kb' }));
  app.get('/health', (_req, res) => res.json({ status: 'ok' }));
  return app;
}
export class HttpError extends Error {
  constructor(public status: number, public code: string, message: string) { super(message); }
}
export function errors(app: express.Express) {
  app.use((_req, _res, next) => next(new HttpError(404, 'NOT_FOUND', 'Route not found')));
  const handler: ErrorRequestHandler = (err, _req, res, _next) => {
    const status = err instanceof HttpError ? err.status : err instanceof ZodError || err.type === 'entity.parse.failed' ? 400 : err.type === 'entity.too.large' ? 413 : 503;
    const code = err instanceof HttpError ? err.code : status === 400 ? 'VALIDATION_ERROR' : status === 413 ? 'PAYLOAD_TOO_LARGE' : 'UNAVAILABLE';
    if (status >= 500) log.error({ err, correlationId: res.locals.correlationId }, 'request failed');
    res.status(status).json({ error: { code, message: status >= 500 ? 'Service temporarily unavailable' : err.message, correlationId: res.locals.correlationId } });
  };
  app.use(handler);
}
