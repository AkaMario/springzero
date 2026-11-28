-- SpringZero: esquema de memoria (plan §3). Idempotente: lo carga Postgres al
-- crear el volumen y la API lo reaplica al arrancar.
-- Un recuerdo nunca se edita: se crea y, si deja de ser cierto, se cierra.

CREATE TABLE IF NOT EXISTS messages (
  id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  user_id    TEXT NOT NULL CHECK (char_length(user_id) BETWEEN 1 AND 64),
  session_id TEXT NOT NULL CHECK (char_length(session_id) BETWEEN 1 AND 64),
  role       TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
  content    TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS memories (
  id                   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  user_id              TEXT NOT NULL CHECK (char_length(user_id) BETWEEN 1 AND 64),
  text                 TEXT NOT NULL,            -- afirmación autocontenida
  keywords             TEXT NOT NULL DEFAULT '', -- sinónimos para la búsqueda
  reason               TEXT NOT NULL,            -- por qué se creó
  source_message_id    BIGINT NOT NULL REFERENCES messages(id),
  valid_from           TIMESTAMPTZ NOT NULL DEFAULT now(),
  valid_to             TIMESTAMPTZ,              -- NULL = vigente
  closed_by_message_id BIGINT REFERENCES messages(id),
  close_reason         TEXT,                     -- por qué dejó de ser cierto
  superseded_by        BIGINT REFERENCES memories(id),
  search               TSVECTOR GENERATED ALWAYS AS
                         (to_tsvector('spanish', text || ' ' || keywords)) STORED,
  CHECK (valid_to IS NULL OR valid_to >= valid_from),
  CHECK (superseded_by IS NULL OR superseded_by <> id)
);

-- Índices del plan
CREATE INDEX IF NOT EXISTS memories_vigentes ON memories (user_id) WHERE valid_to IS NULL;
CREATE INDEX IF NOT EXISTS memories_search   ON memories USING GIN (search);
-- Índices para escalar: panel (todos los recuerdos de un usuario) y reinicio/historial de mensajes
CREATE INDEX IF NOT EXISTS memories_user    ON memories (user_id, valid_from DESC);
CREATE INDEX IF NOT EXISTS messages_user    ON messages (user_id, session_id, created_at);
