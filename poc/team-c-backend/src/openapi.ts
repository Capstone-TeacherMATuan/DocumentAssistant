const errorResponse = { description: 'Consistent error envelope', content: { 'application/json': { schema: { $ref: '#/components/schemas/Error' } } } };
const jobId = { name: 'jobId', in: 'path', required: true, schema: { type: 'string', format: 'uuid' } };
export const openapi = {
  openapi: '3.0.3',
  info: { title: 'C01 Document Processing PoC', version: '0.1.0', description: 'Independent PoC; inline UTF-8 plain text only. At-least-once queue delivery with idempotent database side effects. No authentication: local use only.' },
  servers: [{ url: '/' }],
  components: { schemas: {
    Error: { type: 'object', properties: { error: { type: 'object', required: ['code', 'message', 'correlationId'], properties: { code: { type: 'string' }, message: { type: 'string' }, correlationId: { type: 'string' } } } } },
    Document: { type: 'object', additionalProperties: false, required: ['name', 'text'], properties: { name: { type: 'string', minLength: 1, maxLength: 255 }, text: { type: 'string', minLength: 1, maxLength: 64000 } } },
    Accepted: { type: 'object', properties: { jobId: { type: 'string', format: 'uuid' }, status: { type: 'string' }, correlationId: { type: 'string' } } },
    Job: { type: 'object', properties: { jobId: { type: 'string', format: 'uuid' }, status: { type: 'string', enum: ['pending','processing','completed','failed'] }, attempts: { type: 'integer' }, maxAttempts: { type: 'integer' }, lastError: { type: 'string', nullable: true }, correlationId: { type: 'string' }, createdAt: { type: 'string', format: 'date-time' }, updatedAt: { type: 'string', format: 'date-time' } } },
    Result: { type: 'object', properties: { jobId: { type: 'string', format: 'uuid' }, result: { type: 'object', properties: { name: { type: 'string' }, characters: { type: 'integer' }, words: { type: 'integer' }, lines: { type: 'integer' }, bytes: { type: 'integer' }, sha256: { type: 'string' } } } } },
  } },
  paths: {
    '/api/documents/process': { post: {
      summary: 'Accept a plain text document for asynchronous metadata processing',
      parameters: [
        { name: 'Idempotency-Key', in: 'header', required: true, schema: { type: 'string', pattern: '^[a-zA-Z0-9._:-]{1,128}$' } },
        { name: 'X-Correlation-ID', in: 'header', schema: { type: 'string', maxLength: 128 } },
      ],
      requestBody: { required: true, content: { 'application/json': { schema: { $ref: '#/components/schemas/Document' }, example: { name: 'notes.txt', text: 'Document Assistant reliability proof of concept.' } } } },
      responses: { '202': { description: 'Persisted job accepted; reuse of key and same payload returns original job', headers: { Location: { schema: { type: 'string' } }, 'X-Correlation-ID': { schema: { type: 'string' } } }, content: { 'application/json': { schema: { $ref: '#/components/schemas/Accepted' } } } }, '400': errorResponse, '409': errorResponse, '413': errorResponse, '503': errorResponse },
    } },
    '/api/jobs/{jobId}': { get: { summary: 'Read persistent job status', parameters: [jobId], responses: { '200': { description: 'Job state', content: { 'application/json': { schema: { $ref: '#/components/schemas/Job' } } } }, '400': errorResponse, '404': errorResponse, '503': errorResponse } } },
    '/api/jobs/{jobId}/result': { get: { summary: 'Read committed metadata result', parameters: [jobId], responses: { '200': { description: 'Processing result', content: { 'application/json': { schema: { $ref: '#/components/schemas/Result' } } } }, '400': errorResponse, '404': errorResponse, '409': errorResponse, '503': errorResponse } } },
    '/health': { get: { summary: 'Process liveness', responses: { '200': { description: 'Alive' } } } },
    '/ready': { get: { summary: 'Dependency readiness (database and broker via Document Service)', responses: { '200': { description: 'Ready' }, '503': errorResponse } } },
  },
};
