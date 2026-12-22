# Architecture

```mermaid
flowchart LR
  Client -->|REST + Idempotency-Key| Gateway[API Gateway :8080]
  Gateway -->|REST + X-Correlation-ID| Document[Document Service + outbox relay]
  Document -->|atomic job + outbox| DB[(PostgreSQL)]
  Document -->|persistent publish + confirm| Work[[RabbitMQ durable quorum work queue]]
  Work -->|manual ACK / prefetch 1| Worker[Worker Service]
  Worker -->|attempt + result / retry intent| DB
  Document -->|confirmed exhausted envelope| DLQ[[RabbitMQ durable quorum DLQ]]
  Gateway -->|status / result| Document
```

Gateway owns validation, routing, consistent errors and request correlation. Document owns submission, status, results and outbox delivery. Worker owns execution, attempt budgets, duplicate suppression and ACK. The relay is a background task inside Document, not a fourth service. PostgreSQL and RabbitMQ are infrastructure.

```mermaid
sequenceDiagram
  participant C as Client
  participant G as Gateway
  participant D as Document / relay
  participant P as PostgreSQL
  participant Q as RabbitMQ
  participant W as Worker
  C->>G: POST document + key + correlation
  G->>D: validated request + correlation
  D->>P: TX INSERT job + outbox (unique key)
  P-->>D: COMMIT
  D-->>G: 202 job ID
  G-->>C: 202 + Location + correlation
  D->>P: lock due outbox row
  D->>Q: mandatory persistent publish
  Q-->>D: publisher confirm
  D->>P: mark published, COMMIT
  Q->>W: delivery (unacknowledged)
  W->>P: advisory job lock; read terminal state
  alt completed / stale duplicate
    W->>P: duplicate_suppressed event
    W->>Q: ACK
  else new attempt
    W->>P: TX reserve bounded attempt
    W->>W: bounded plain text processing
    alt success
      W->>P: TX unique result + completed state
      P-->>W: COMMIT
      Note over W,Q: Crash here redelivers; completed check suppresses
      W->>Q: ACK
    else failure / timeout / interrupted predecessor
      W->>P: TX failure + due retry or DLQ outbox
      P-->>W: COMMIT
      W->>Q: ACK original
      D->>P: read due retry/DLQ intent
      D->>Q: persistent retry or DLQ publish + confirm
    end
  end
  C->>G: GET job / result
  G->>D: GET with request correlation
  D->>P: read persisted state
  D-->>C: status / metadata via Gateway
```

Job identity and correlation ID are carried in the envelope, AMQP properties, job row, database events and structured logs. Retry envelopes additionally carry generation, attempt, reason and exhaustion flag. The database remains authoritative for identity, trace and attempt budget.
