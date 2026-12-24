import asyncpg
import httpx
from temporalio import activity

from thedope.config import load_settings
from thedope.schema import make_dsn


async def _embed(client: httpx.AsyncClient, base_url: str, model: str, texts: list[str]) -> list[list[float]]:
    resp = await client.post(
        f"{base_url}/v1/embeddings",
        json={"model": model, "input": texts},
        timeout=60,
    )
    resp.raise_for_status()
    data = resp.json()["data"]
    return [item["embedding"] for item in sorted(data, key=lambda x: x["index"])]


@activity.defn
async def embed_items_activity() -> int:
    settings = load_settings()
    dsn = make_dsn(
        settings.db_host, settings.db_port,
        settings.db_name, settings.db_user, settings.db_password,
    )

    conn = await asyncpg.connect(dsn)
    embedded = 0
    batch_size = 32

    try:
        rows = await conn.fetch(
            "SELECT id, title, content FROM raw_items WHERE embedding IS NULL ORDER BY ingested_at DESC"
        )

        async with httpx.AsyncClient() as client:
            for i in range(0, len(rows), batch_size):
                batch = rows[i:i + batch_size]
                activity.heartbeat(f"embedding batch {i // batch_size + 1}/{(len(rows) + batch_size - 1) // batch_size}")

                texts = [f"{r['title']} {r['content'] or ''}"[:2048] for r in batch]
                embeddings = await _embed(client, settings.embed_base_url, settings.embed_model, texts)

                for row, emb in zip(batch, embeddings):
                    vec_str = "[" + ",".join(str(v) for v in emb) + "]"
                    await conn.execute(
                        "UPDATE raw_items SET embedding = $1::vector WHERE id = $2",
                        vec_str, row["id"],
                    )
                    embedded += 1

    finally:
        await conn.close()

    activity.logger.info(f"Embedded {embedded} items")
    return embedded
