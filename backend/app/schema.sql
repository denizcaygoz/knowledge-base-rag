-- Safe to run more than once.
CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA public;

CREATE TABLE IF NOT EXISTS documents (
    id text PRIMARY KEY,
    title text NOT NULL,
    file_name text NOT NULL UNIQUE,
    author text NOT NULL,
    department text NOT NULL,
    version text NOT NULL,
    status text NOT NULL CHECK (status IN ('active', 'superseded')),
    created_date date NOT NULL,
    last_updated_date date NOT NULL,
    effective_from date NOT NULL,
    effective_to date,
    locations text[] NOT NULL,
    -- Who may read the document. The search filters by this column.
    access text NOT NULL CHECK (access IN ('all', 'hr', 'engineering'))
);

CREATE TABLE IF NOT EXISTS document_relations (
    document_id text NOT NULL REFERENCES documents ON DELETE CASCADE,
    related_id text NOT NULL REFERENCES documents ON DELETE CASCADE,
    kind text NOT NULL CHECK (kind IN ('supersedes', 'related')),
    PRIMARY KEY (document_id, related_id, kind)
);

CREATE TABLE IF NOT EXISTS chunks (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    document_id text NOT NULL REFERENCES documents ON DELETE CASCADE,
    position integer NOT NULL,
    section text NOT NULL,
    start_page integer NOT NULL,
    end_page integer NOT NULL,
    content text NOT NULL,
    -- A list of [page, x0, top, x1, bottom, text], used to highlight the passage in the PDF.
    word_boxes jsonb NOT NULL,
    -- No fixed length, because embedding models differ. All vectors come from the model of the
    -- latest row in index_runs.
    embedding vector NOT NULL,
    UNIQUE (document_id, position)
);

CREATE TABLE IF NOT EXISTS index_runs (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    created_at timestamptz NOT NULL DEFAULT now(),
    embedding_model text NOT NULL,
    chunking text NOT NULL,
    documents integer NOT NULL,
    chunks integer NOT NULL
);

-- Which paragraphs the language model found suspicious. Holds fingerprints and no text.
CREATE TABLE IF NOT EXISTS paragraph_checks (
    fingerprint text PRIMARY KEY,
    is_suspicious boolean NOT NULL
);

-- The id is a secret random value in a cookie. The role never changes; another role means another
-- conversation.
CREATE TABLE IF NOT EXISTS conversations (
    id text PRIMARY KEY,
    role text NOT NULL CHECK (role IN ('employee', 'hr', 'engineer')),
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS messages (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    conversation_id text NOT NULL REFERENCES conversations ON DELETE CASCADE,
    sender text NOT NULL CHECK (sender IN ('user', 'assistant')),
    content text NOT NULL,
    -- Only for answers.
    outcome text CHECK (outcome IN ('answered', 'not_found', 'unverified')),
    citations jsonb NOT NULL DEFAULT '[]',
    created_at timestamptz NOT NULL DEFAULT now()
);

-- How an answer came about. The passages are listed without their text, so that no copy of a
-- restricted document stays here when its access level changes.
CREATE TABLE IF NOT EXISTS traces (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    message_id bigint NOT NULL UNIQUE REFERENCES messages ON DELETE CASCADE,
    allowed_access text[] NOT NULL,
    passages jsonb NOT NULL,
    invalid_markers jsonb NOT NULL,
    embedding_model text NOT NULL,
    llm_model text NOT NULL,
    prompt_tokens integer NOT NULL,
    answer_tokens integer NOT NULL,
    seconds jsonb NOT NULL
);
-- The answer reached the token limit.
ALTER TABLE messages ADD COLUMN IF NOT EXISTS cut_off boolean NOT NULL DEFAULT false;
-- The past time that the question names, as [start, end]. Without it, old documents are left out.
ALTER TABLE traces ADD COLUMN IF NOT EXISTS period jsonb;
-- What was searched for, if the question had to be completed from the conversation before it.
ALTER TABLE traces ADD COLUMN IF NOT EXISTS completed_question text;
-- Which model ordered the passages. Without one, they are in the order of the search.
ALTER TABLE traces ADD COLUMN IF NOT EXISTS reranker_model text;
