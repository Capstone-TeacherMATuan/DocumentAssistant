import swaggerUi from 'swagger-ui-express';
import { appBase, errors, HttpError, log } from './http.js';
import { config } from './config.js';
import { documentSchema } from './processing.js';
import { z } from 'zod';
import { openapi } from './openapi.js';

const app = appBase();
const upstream = process.env.DOCUMENT_URL ?? 'http://localhost:3001';
app.get('/ready', async (_req, res) => {
  const response = await fetch(`${upstream}/ready`, { signal: AbortSignal.timeout(3000) });
  res.status(response.ok ? 200 : 503).json({ ready: response.ok });
});
app.get('/openapi.json', (_req, res) => res.json(openapi));
app.use('/docs', swaggerUi.serve, swaggerUi.setup(openapi));
app.use('/api', async (req, res) => {
  if (req.method === 'POST' && req.path === '/documents/process') {
    z.string().regex(/^[a-zA-Z0-9._:-]{1,128}$/).parse(req.header('idempotency-key'));
    documentSchema.parse(req.body);
  } else if (req.method === 'GET' && /^\/jobs\/[^/]+(?:\/result)?$/.test(req.path)) {
    z.uuid().parse(req.path.split('/')[2]);
  } else throw new HttpError(404, 'NOT_FOUND', 'Route not found');
  const response = await fetch(`${upstream}/api${req.path}`, {
    method: req.method,
    headers: {
      'content-type': 'application/json', 'x-correlation-id': res.locals.correlationId as string,
      ...(req.header('idempotency-key') ? { 'idempotency-key': req.header('idempotency-key')! } : {}),
    },
    ...(req.method === 'POST' ? { body: JSON.stringify(req.body) } : {}),
    signal: AbortSignal.timeout(5000),
  });
  const location = response.headers.get('location');
  if (location) res.setHeader('location', location);
  res.status(response.status).type('json').send(await response.text());
});
errors(app);
app.listen(config.port, () => log.info({ port: config.port }, 'gateway listening'));
