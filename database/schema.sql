-- Reference schema (SQLAlchemy models in models.py are the source of truth;
-- this file mirrors them for documentation / manual setup purposes).

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS card_documents (
    document_id     SERIAL PRIMARY KEY,
    card_name       VARCHAR(120) NOT NULL,
    issuer          VARCHAR(80) NOT NULL,
    document_type   VARCHAR(80) DEFAULT 'reward_terms',
    effective_date  DATE,
    source_url      VARCHAR(500),
    uploaded_at     TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS document_chunks (
    chunk_id        SERIAL PRIMARY KEY,
    document_id     INTEGER REFERENCES card_documents(document_id),
    card_name       VARCHAR(120) NOT NULL,
    chunk_text      TEXT NOT NULL,
    page_number     INTEGER,
    embedding       VECTOR(1536) NOT NULL,
    metadata_json   TEXT
);

CREATE INDEX IF NOT EXISTS document_chunks_embedding_idx
    ON document_chunks USING hnsw (embedding vector_cosine_ops);

CREATE TABLE IF NOT EXISTS reward_rules (
    rule_id             SERIAL PRIMARY KEY,
    card_name           VARCHAR(120) NOT NULL,
    spend_category      VARCHAR(80) NOT NULL,
    reward_type         VARCHAR(40) NOT NULL,
    reward_rate         FLOAT NOT NULL,
    reward_unit         VARCHAR(80) NOT NULL,
    monthly_cap         FLOAT,
    annual_cap          FLOAT,
    exclusion_flag      BOOLEAN DEFAULT FALSE,
    milestone_condition TEXT,
    source_document_id  INTEGER REFERENCES card_documents(document_id),
    source_chunk_id     INTEGER REFERENCES document_chunks(chunk_id),
    confidence_score    FLOAT DEFAULT 1.0
);

CREATE TABLE IF NOT EXISTS transfer_partners (
    partner_id              SERIAL PRIMARY KEY,
    card_name               VARCHAR(120) NOT NULL,
    partner_name            VARCHAR(120) NOT NULL,
    partner_type            VARCHAR(40) NOT NULL,
    transfer_ratio          VARCHAR(40) NOT NULL,
    minimum_transfer_points FLOAT,
    maximum_transfer_points FLOAT,
    effective_date          DATE,
    source_document_id      INTEGER REFERENCES card_documents(document_id),
    source_chunk_id         INTEGER REFERENCES document_chunks(chunk_id)
);

CREATE TABLE IF NOT EXISTS user_profiles (
    user_id                 VARCHAR(80) PRIMARY KEY,
    cards_owned             TEXT,
    preferred_reward_type   VARCHAR(40),
    point_valuation         FLOAT,
    monthly_spend_pattern   TEXT,
    preferred_partners      TEXT,
    conversation_summary    TEXT
);

CREATE TABLE IF NOT EXISTS recommendation_logs (
    query_id            SERIAL PRIMARY KEY,
    user_id              VARCHAR(80),
    query_text           TEXT NOT NULL,
    retrieved_chunks     TEXT,
    recommended_card     VARCHAR(120),
    estimated_value      FLOAT,
    confidence_score     VARCHAR(40),
    latency_ms           FLOAT,
    token_usage          INTEGER,
    user_feedback        VARCHAR(20),
    created_at           TIMESTAMP DEFAULT NOW()
);
