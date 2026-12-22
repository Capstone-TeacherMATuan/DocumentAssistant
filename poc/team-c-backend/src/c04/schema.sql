CREATE TABLE IF NOT EXISTS rooms (
  id text PRIMARY KEY,
  org text NOT NULL,
  kind text NOT NULL CHECK (kind IN ('direct','group','document')),
  label text NOT NULL
);
CREATE TABLE IF NOT EXISTS members (
  room text REFERENCES rooms(id) ON DELETE CASCADE,
  actor text,
  PRIMARY KEY (room, actor)
);
CREATE TABLE IF NOT EXISTS attachments (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  room text NOT NULL REFERENCES rooms(id),
  owner text NOT NULL,
  filename text NOT NULL,
  mime text NOT NULL,
  data bytea NOT NULL,
  CHECK (octet_length(data) BETWEEN 1 AND 5242880)
);
CREATE TABLE IF NOT EXISTS messages (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  room text NOT NULL REFERENCES rooms(id),
  sender text NOT NULL,
  op uuid NOT NULL,
  body text NOT NULL,
  attachment uuid REFERENCES attachments(id),
  sent_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  UNIQUE (room, sender, op),
  CHECK (length(body)<=2000 AND (length(body)>0 OR attachment IS NOT NULL))
);
CREATE INDEX IF NOT EXISTS messages_room_cursor ON messages(room,id);
INSERT INTO rooms VALUES ('dm','a','direct','Alice ↔ Bob'),('group','a','group','Team A'),
 ('doc','a','document','Discussion · document A'),('other','b','group','Team B')
 ON CONFLICT DO NOTHING;
INSERT INTO members VALUES ('dm','alice'),('dm','bob'),('doc','alice'),('doc','bob'),
 ('other','outsider'),('group','alice'),('group','bob'),('group','carol')
 ON CONFLICT DO NOTHING;
