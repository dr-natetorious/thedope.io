import asyncpg
from temporalio import activity

from thedope.config import load_settings
from thedope.schema import make_dsn

CLUSTER_THRESHOLD = 0.82
STORY_MATCH_THRESHOLD = 0.75
MIN_CONTENT_CHARS = 100


def _parse_vec(emb) -> list[float]:
    if emb is None:
        return []
    if isinstance(emb, (list, tuple)):
        return list(emb)
    return [float(v) for v in str(emb).strip('[]').split(',')]


def _vec_str(vec: list[float]) -> str:
    return "[" + ",".join(str(v) for v in vec) + "]"


def _centroid(vecs: list[list[float]]) -> list[float]:
    if not vecs:
        return []
    n = len(vecs[0])
    c = [sum(v[i] for v in vecs) / len(vecs) for i in range(n)]
    norm = sum(x * x for x in c) ** 0.5
    return [x / norm for x in c] if norm > 0 else c


@activity.defn
async def cluster_candidates_activity() -> list[dict]:
    settings = load_settings()
    dsn = make_dsn(
        settings.db_host, settings.db_port,
        settings.db_name, settings.db_user, settings.db_password,
    )

    conn = await asyncpg.connect(dsn)
    try:
        rows = await conn.fetch(
            """
            SELECT id, embedding
            FROM raw_items
            WHERE clustered = false
              AND embedding IS NOT NULL
              AND length(COALESCE(content, '')) >= $1
            ORDER BY ingested_at DESC
            """,
            MIN_CONTENT_CHARS,
        )

        if not rows:
            return []

        assigned: set[int] = set()
        clusters: list[dict] = []

        for i, row in enumerate(rows):
            if row['id'] in assigned:
                continue

            activity.heartbeat(f"clustering {i + 1}/{len(rows)}")

            vec = _parse_vec(row['embedding'])
            if not vec:
                continue

            vec_s = _vec_str(vec)

            similar = await conn.fetch(
                """
                SELECT id, embedding
                FROM raw_items
                WHERE clustered = false
                  AND embedding IS NOT NULL
                  AND id != $1
                  AND 1 - (embedding <=> $2::vector) > $3
                LIMIT 50
                """,
                row['id'], vec_s, CLUSTER_THRESHOLD,
            )

            cluster_ids = [row['id']] + [
                r['id'] for r in similar if r['id'] not in assigned
            ]
            all_vecs = [vec] + [
                _parse_vec(r['embedding']) for r in similar
                if r['id'] not in assigned and r['embedding'] is not None
            ]
            assigned.update(cluster_ids)

            centroid = _centroid(all_vecs)
            if not centroid:
                continue
            centroid_s = _vec_str(centroid)

            match = await conn.fetchrow(
                """
                SELECT id, headline, tldr, body,
                       1 - (centroid <=> $1::vector) AS similarity
                FROM published_stories
                WHERE centroid IS NOT NULL
                ORDER BY centroid <=> $1::vector
                LIMIT 1
                """,
                centroid_s,
            )

            existing_story_id = None
            existing_headline = None
            existing_tldr = None
            existing_body = None

            if match and (match['similarity'] or 0) > STORY_MATCH_THRESHOLD:
                existing_story_id = match['id']
                existing_headline = match['headline']
                existing_tldr = match['tldr']
                existing_body = (match['body'] or '')[:2000]

            clusters.append({
                "article_ids": cluster_ids,
                "existing_story_id": existing_story_id,
                "existing_headline": existing_headline,
                "existing_tldr": existing_tldr,
                "existing_body": existing_body,
            })

        if assigned:
            await conn.execute(
                "UPDATE raw_items SET clustered = true WHERE id = ANY($1)",
                list(assigned),
            )

        activity.logger.info(f"Produced {len(clusters)} clusters from {len(rows)} items")
        return clusters

    finally:
        await conn.close()


@activity.defn
async def prune_raw_items_activity() -> int:
    settings = load_settings()
    dsn = make_dsn(
        settings.db_host, settings.db_port,
        settings.db_name, settings.db_user, settings.db_password,
    )
    conn = await asyncpg.connect(dsn)
    try:
        result = await conn.execute(
            "DELETE FROM raw_items WHERE ingested_at < NOW() - INTERVAL '7 days'"
        )
        count = int(result.split()[-1])
        activity.logger.info(f"Pruned {count} raw items")
        return count
    finally:
        await conn.close()
