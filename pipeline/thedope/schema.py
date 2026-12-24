import asyncpg

SCHEMA = """
CREATE TABLE IF NOT EXISTS raw_items (
    id           SERIAL PRIMARY KEY,
    url_hash     TEXT UNIQUE NOT NULL,
    url          TEXT NOT NULL,
    title        TEXT,
    content      TEXT,
    outlet       TEXT,
    author       TEXT,
    published_at TIMESTAMPTZ,
    image_url    TEXT,
    embedding    vector(1024),
    ingested_at  TIMESTAMPTZ DEFAULT NOW(),
    clustered    BOOLEAN DEFAULT false
);

CREATE INDEX IF NOT EXISTS raw_items_embedding_idx ON raw_items
    USING hnsw (embedding vector_cosine_ops)
    WITH (m = 16, ef_construction = 64);
CREATE INDEX IF NOT EXISTS raw_items_unclustered_idx ON raw_items (id)
    WHERE clustered = false AND embedding IS NOT NULL;
CREATE INDEX IF NOT EXISTS raw_items_ingested_idx ON raw_items (ingested_at);

CREATE TABLE IF NOT EXISTS published_stories (
    id              SERIAL PRIMARY KEY,
    slug            TEXT UNIQUE NOT NULL,
    headline        TEXT NOT NULL,
    category        TEXT NOT NULL,
    tldr            TEXT,
    body            TEXT,
    delta           TEXT,
    centroid        vector(1024),
    image_url       TEXT,
    article_count   INT DEFAULT 0,
    first_published TIMESTAMPTZ DEFAULT NOW(),
    last_updated    TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS stories_centroid_idx ON published_stories
    USING hnsw (centroid vector_cosine_ops)
    WITH (m = 16, ef_construction = 64);
CREATE INDEX IF NOT EXISTS stories_updated_idx ON published_stories (last_updated DESC);

CREATE TABLE IF NOT EXISTS story_sources (
    id              SERIAL PRIMARY KEY,
    story_id        INT NOT NULL REFERENCES published_stories(id) ON DELETE CASCADE,
    citation_number INT NOT NULL,
    url             TEXT NOT NULL,
    title           TEXT,
    outlet          TEXT,
    author          TEXT,
    published_at    TIMESTAMPTZ,
    raw_item_id     INT REFERENCES raw_items(id) ON DELETE SET NULL,
    UNIQUE (story_id, citation_number)
);

CREATE INDEX IF NOT EXISTS story_sources_story_idx ON story_sources (story_id);

CREATE TABLE IF NOT EXISTS story_updates (
    id         SERIAL PRIMARY KEY,
    story_id   INT NOT NULL REFERENCES published_stories(id) ON DELETE CASCADE,
    delta      TEXT NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS story_updates_story_idx ON story_updates (story_id, created_at DESC);
"""


async def init_schema(dsn: str) -> None:
    conn = await asyncpg.connect(dsn)
    try:
        await conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
        await conn.execute(SCHEMA)
    finally:
        await conn.close()


def make_dsn(host: str, port: int, name: str, user: str, password: str) -> str:
    return f"postgresql://{user}:{password}@{host}:{port}/{name}"
