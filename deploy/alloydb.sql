CREATE TABLE IF NOT EXISTS evidence (
 id text PRIMARY KEY CHECK (length(id)=64),
 payload jsonb NOT NULL
);
CREATE INDEX IF NOT EXISTS evidence_search ON evidence USING gin (to_tsvector('simple',payload::text));
