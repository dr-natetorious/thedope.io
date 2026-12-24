import hashlib
import asyncpg
import feedparser
import httpx
from datetime import datetime, timezone
from temporalio import activity

from thedope.config import load_settings, load_feeds
from thedope.schema import make_dsn


def _extract_image(entry) -> str | None:
    if hasattr(entry, 'media_content') and entry.media_content:
        url = entry.media_content[0].get('url')
        if url:
            return url
    if hasattr(entry, 'enclosures') and entry.enclosures:
        for enc in entry.enclosures:
            url = enc.get('href') or enc.get('url', '')
            if url and any(url.lower().endswith(ext) for ext in ('.jpg', '.jpeg', '.png', '.webp')):
                return url
    if hasattr(entry, 'links'):
        for link in entry.links:
            if link.get('type', '').startswith('image'):
                return link.get('href')
    return None


def _extract_author(entry) -> str | None:
    author = entry.get('author') or entry.get('author_detail', {}).get('name')
    return author[:200] if author else None


@activity.defn
async def poll_feeds_activity() -> int:
    settings = load_settings()
    feeds = load_feeds()
    dsn = make_dsn(
        settings.db_host, settings.db_port,
        settings.db_name, settings.db_user, settings.db_password,
    )

    conn = await asyncpg.connect(dsn)
    inserted = 0

    try:
        async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
            for feed in feeds:
                activity.heartbeat(f"polling {feed.outlet}")
                try:
                    resp = await client.get(feed.url)
                    parsed = feedparser.parse(resp.text)
                except Exception as e:
                    activity.logger.warning(f"Failed to fetch {feed.outlet}: {e}")
                    continue

                for entry in parsed.entries:
                    url = entry.get("link", "")
                    if not url:
                        continue

                    url_hash = hashlib.sha256(url.encode()).hexdigest()
                    title = entry.get("title", "")
                    content = entry.get("summary", "") or entry.get("content", [{}])[0].get("value", "")
                    image_url = _extract_image(entry)
                    author = _extract_author(entry)

                    pub = entry.get("published_parsed") or entry.get("updated_parsed")
                    published_at = datetime(*pub[:6], tzinfo=timezone.utc) if pub else None

                    try:
                        await conn.execute(
                            """
                            INSERT INTO raw_items
                                (url_hash, url, title, content, outlet, author, published_at, image_url)
                            VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
                            ON CONFLICT (url_hash) DO UPDATE SET
                                image_url = COALESCE(EXCLUDED.image_url, raw_items.image_url)
                            """,
                            url_hash, url, title, content[:10000],
                            feed.outlet, author, published_at, image_url,
                        )
                        inserted += 1
                    except Exception as e:
                        activity.logger.warning(f"Insert failed for {url}: {e}")

    finally:
        await conn.close()

    activity.logger.info(f"Polled {len(feeds)} feeds, inserted {inserted} items")
    return inserted
