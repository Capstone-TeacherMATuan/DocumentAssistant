CREATE TABLE contention_recovery (
 job_id uuid NOT NULL REFERENCES jobs(id), generation integer NOT NULL CHECK (generation>=0),
 retries integer NOT NULL DEFAULT 0, max_retries integer NOT NULL CHECK (max_retries BETWEEN 1 AND 10),
 state text NOT NULL DEFAULT 'new' CHECK (state IN ('new','scheduled','parked','released','resolved')),
 releases integer NOT NULL DEFAULT 0, available_at timestamptz NOT NULL DEFAULT now(),
 created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(job_id,generation), CHECK(retries BETWEEN 0 AND max_retries)
);
CREATE INDEX contention_parked_due ON contention_recovery(available_at) WHERE state='parked';
