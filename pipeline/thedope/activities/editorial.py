import asyncpg
import httpx
import json
import re
from temporalio import activity

from thedope.config import load_settings
from thedope.schema import make_dsn

VOICE = """\
Voice: Jon Stewart, not Tucker Carlson.
- Find the absurdity already in the facts. Don't manufacture it.
- "Of course", "naturally", "classic [X]" — these do a lot of work.
- The first sentence must be interesting, not just true.
- Wit sharpens the point. It doesn't replace it.
- Treat the reader as smart. No hand-holding.
- Never: outrage bait, fear-mongering, leading rhetorical questions, both-sides-ism.
- Never use: announced, unveiled, underscores, highlights, amid, leverage, \
it's worth noting, this demonstrates, it remains to be seen.
- Short sentences. Active voice. Concrete numbers. The "so what" in the sentence itself."""

EDITORIAL_PROMPT = """\
You are a seasoned news editor deciding what's worth publishing today.

Publish if: genuinely new information, real-world impact, something the reader \
couldn't get from headlines alone, or a story that finally makes sense of a confusing situation.

Skip if: press releases dressed as news, minor appointments, nothing that actually changed, \
pure market noise with no narrative.

{context}

Incoming articles:
{articles}

Respond ONLY with valid JSON: {{"publish": true, "reason": "one sentence"}}"""

WRITER_PROMPT = """\
{voice}

You are a sharp reporter. Write a news story from these labeled articles.
Cite EVERY factual claim with its source number inline as [n]. Every fact needs a citation.
Focus on getting facts right. Prose will be tightened by an editor after.

{context}

Articles:
{articles}

Respond ONLY with valid JSON:
{{
  "headline": "specific, under 12 words, no vague clickbait",
  "category": "Business|Tech|Markets|Politics|Culture",
  "tldr": "one punchy sentence — the single most important thing, real numbers if you have them",
  "body": "3-5 paragraphs with [n] citations throughout every factual claim",
  "delta": "2-3 sentences on what specifically changed since the last update (null if this is a new story)"
}}"""

EDITOR_PROMPT = """\
{voice}

You are a sharp human editor. A junior reporter wrote this draft. Make it worth reading.

Rules:
1. Make the first sentence the most interesting sentence in the piece.
2. Cut any sentence that adds no new information.
3. Passive → active. Vague → specific. "A significant amount" → the actual number.
4. Kill these on sight: "it's worth noting", "this underscores", "in conclusion", \
"furthermore", "it remains to be seen", "announced", "unveiled", "demonstrated", \
"highlighted", "amid", "leverage".
5. Find the wry observation already in the facts. Don't add jokes.
6. Keep ALL [n] citation markers exactly where they are. Do not remove or renumber them.

Return ONLY the rewritten body text. No JSON wrapper. No intro sentence. No commentary.

Draft:
{draft}"""


def _format_articles(rows: list[dict]) -> str:
    parts = []
    for i, r in enumerate(rows, 1):
        outlet = r.get('outlet') or 'Unknown'
        title = r.get('title') or '(no title)'
        content = (r.get('content') or '')[:800]
        parts.append(f"[{i}] {outlet} — {title}\n{content}")
    return "\n\n".join(parts)


def _slug(headline: str) -> str:
    s = re.sub(r'[^a-z0-9]+', '-', headline.lower()).strip('-')
    return s[:80]


def _parse_json(text: str) -> dict:
    start = text.find('{')
    end = text.rfind('}') + 1
    if start == -1 or end == 0:
        raise ValueError("no JSON found")
    return json.loads(text[start:end])


def _vec_str(vec: list[float]) -> str:
    return "[" + ",".join(str(v) for v in vec) + "]"


def _parse_vec(emb) -> list[float]:
    if emb is None:
        return []
    if isinstance(emb, (list, tuple)):
        return list(emb)
    return [float(v) for v in str(emb).strip('[]').split(',')]


def _centroid(vecs: list[list[float]]) -> list[float] | None:
    if not vecs:
        return None
    n = len(vecs[0])
    c = [sum(v[i] for v in vecs) / len(vecs) for i in range(n)]
    norm = sum(x * x for x in c) ** 0.5
    return [x / norm for x in c] if norm > 0 else c


async def _llm(
    client: httpx.AsyncClient,
    base_url: str,
    model: str,
    prompt: str,
    temperature: float = 0.15,
) -> str:
    resp = await client.post(
        f"{base_url}/v1/chat/completions",
        json={
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": temperature,
            "chat_template_kwargs": {"enable_thinking": False},
        },
        timeout=180,
    )
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"].get("content", "")


@activity.defn
async def process_story_activity(cluster: dict) -> bool:
    """
    cluster keys:
      article_ids: list[int]
      existing_story_id: int | None
      existing_headline: str | None
      existing_tldr: str | None
      existing_body: str | None   (capped at 2000 chars)
    Returns True if a story was published or updated.
    """
    settings = load_settings()
    dsn = make_dsn(
        settings.db_host, settings.db_port,
        settings.db_name, settings.db_user, settings.db_password,
    )
    conn = await asyncpg.connect(dsn)

    try:
        article_ids = cluster["article_ids"]
        existing_story_id = cluster.get("existing_story_id")
        is_update = existing_story_id is not None

        rows = await conn.fetch(
            """
            SELECT id, title, content, outlet, author, url, published_at, image_url, embedding
            FROM raw_items
            WHERE id = ANY($1)
            ORDER BY published_at DESC NULLS LAST
            """,
            article_ids,
        )
        if not rows:
            return False

        articles_text = _format_articles([dict(r) for r in rows])

        # Step 1: editorial select
        activity.heartbeat("editorial_select")
        if is_update:
            context = (
                f"We already published this story:\n"
                f"Headline: {cluster.get('existing_headline')}\n\n"
                f"{cluster.get('existing_body', '')}\n\n"
                f"Question: Has anything meaningfully changed? Ignore press releases, "
                f"minor appointments, and incremental non-news."
            )
        else:
            context = (
                "Question: Is this worth publishing as a new story? "
                "Consider novelty, real-world impact, and whether it makes the reader smarter."
            )

        async with httpx.AsyncClient() as client:
            editorial_resp = await _llm(
                client,
                settings.litellm_base_url,
                settings.litellm_model,
                EDITORIAL_PROMPT.format(context=context, articles=articles_text),
            )

        try:
            editorial = _parse_json(editorial_resp)
        except Exception:
            activity.logger.warning(f"Editorial parse failed: {editorial_resp[:200]}")
            return False

        if not editorial.get("publish"):
            activity.logger.info(f"Skipped: {editorial.get('reason', 'not newsworthy')}")
            return False

        # Step 2: write draft (reporter pass)
        activity.heartbeat("write_draft")
        if is_update:
            writer_context = (
                f"EXISTING STORY — update this, don't rewrite from scratch:\n"
                f"Headline: {cluster.get('existing_headline')}\n"
                f"Current body: {cluster.get('existing_body', '')}"
            )
        else:
            writer_context = ""

        async with httpx.AsyncClient() as client:
            draft_resp = await _llm(
                client,
                settings.litellm_base_url,
                settings.litellm_model,
                WRITER_PROMPT.format(
                    voice=VOICE,
                    context=writer_context,
                    articles=articles_text,
                ),
                temperature=0.25,
            )

        try:
            draft = _parse_json(draft_resp)
        except Exception:
            activity.logger.warning(f"Draft parse failed: {draft_resp[:200]}")
            return False

        headline = (draft.get("headline") or "").strip()
        category = draft.get("category") or "Business"
        tldr = (draft.get("tldr") or "").strip()
        body_draft = (draft.get("body") or "").strip()
        delta = (draft.get("delta") or "").strip() or None

        if not headline or not body_draft:
            return False

        # Step 3: edit draft (editor pass)
        activity.heartbeat("edit_draft")
        async with httpx.AsyncClient() as client:
            body = await _llm(
                client,
                settings.litellm_base_url,
                settings.litellm_model,
                EDITOR_PROMPT.format(voice=VOICE, draft=body_draft),
                temperature=0.55,
            )
        body = body.strip()

        # Step 4: publish
        activity.heartbeat("publish")

        vecs = [_parse_vec(r["embedding"]) for r in rows if r["embedding"] is not None]
        centroid = _centroid(vecs)
        centroid_s = _vec_str(centroid) if centroid else None

        image_url = next((r["image_url"] for r in rows if r.get("image_url")), None)

        async with conn.transaction():
            if is_update:
                await conn.execute(
                    """
                    UPDATE published_stories
                    SET tldr         = $1,
                        body         = $2,
                        delta        = $3,
                        centroid     = COALESCE($4::vector, centroid),
                        image_url    = COALESCE($5, image_url),
                        article_count = article_count + $6,
                        last_updated = NOW()
                    WHERE id = $7
                    """,
                    tldr, body, delta,
                    centroid_s, image_url,
                    len(rows), existing_story_id,
                )
                story_id = existing_story_id

                if delta:
                    await conn.execute(
                        "INSERT INTO story_updates (story_id, delta) VALUES ($1, $2)",
                        story_id, delta,
                    )
            else:
                base_slug = _slug(headline)
                # Ensure uniqueness
                taken = await conn.fetchval(
                    "SELECT COUNT(*) FROM published_stories WHERE slug LIKE $1",
                    f"{base_slug}%",
                )
                story_slug = base_slug if not taken else f"{base_slug}-{taken}"

                story_id = await conn.fetchval(
                    """
                    INSERT INTO published_stories
                        (slug, headline, category, tldr, body, delta,
                         centroid, image_url, article_count)
                    VALUES ($1, $2, $3, $4, $5, $6, $7::vector, $8, $9)
                    RETURNING id
                    """,
                    story_slug, headline, category, tldr, body, delta,
                    centroid_s, image_url, len(rows),
                )

            max_cite = await conn.fetchval(
                "SELECT COALESCE(MAX(citation_number), 0) FROM story_sources WHERE story_id = $1",
                story_id,
            )
            for i, row in enumerate(rows, max_cite + 1):
                try:
                    await conn.execute(
                        """
                        INSERT INTO story_sources
                            (story_id, citation_number, url, title, outlet,
                             author, published_at, raw_item_id)
                        VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
                        ON CONFLICT (story_id, citation_number) DO NOTHING
                        """,
                        story_id, i, row["url"], row["title"], row["outlet"],
                        row.get("author"), row.get("published_at"), row["id"],
                    )
                except Exception as e:
                    activity.logger.warning(f"Source insert failed: {e}")

        action = "Updated" if is_update else "Published"
        activity.logger.info(f"{action}: {headline}")
        return True

    finally:
        await conn.close()
