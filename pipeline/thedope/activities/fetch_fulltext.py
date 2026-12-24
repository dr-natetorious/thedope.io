import asyncio
import asyncpg
from temporalio import activity

from thedope.config import load_settings
from thedope.schema import make_dsn

CONTENT_MIN_CHARS = 300
FETCH_TIMEOUT = 12.0
EXTRACT_TIMEOUT = 8.0


async def _fetch_article_text(url: str) -> str | None:
    try:
        import trafilatura
        downloaded = await asyncio.wait_for(
            asyncio.to_thread(trafilatura.fetch_url, url),
            timeout=FETCH_TIMEOUT,
        )
        if not downloaded:
            return None
        text = await asyncio.wait_for(
            asyncio.to_thread(
                trafilatura.extract,
                downloaded,
                include_comments=False,
                include_tables=False,
                no_fallback=False,
            ),
            timeout=EXTRACT_TIMEOUT,
        )
        return text
    except Exception:
        return None


@activity.defn
async def fetch_fulltext_activity() -> int:
    settings = load_settings()
    dsn = make_dsn(
        settings.db_host, settings.db_port,
        settings.db_name, settings.db_user, settings.db_password,
    )

    conn = await asyncpg.connect(dsn)
    fetched = 0

    try:
        rows = await conn.fetch(
            """
            SELECT id, url FROM raw_items
            WHERE embedding IS NULL
              AND (content IS NULL OR length(content) < $1)
            ORDER BY ingested_at DESC
            LIMIT 200
            """,
            CONTENT_MIN_CHARS,
        )

        for row in rows:
            activity.heartbeat(f"fetching {row['url'][:80]}")
            text = await _fetch_article_text(row['url'])
            if text and len(text) > CONTENT_MIN_CHARS:
                await conn.execute(
                    "UPDATE raw_items SET content = $1 WHERE id = $2",
                    text[:10000], row['id'],
                )
                fetched += 1

    finally:
        await conn.close()

    activity.logger.info(f"Fetched full text for {fetched} items")
    return fetched
