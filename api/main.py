import json as _json
import os
import asyncpg
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="itsdo.pe API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def _dsn() -> str:
    return "postgresql://{user}:{password}@{host}:{port}/{name}".format(
        user=os.getenv("DB_USER", "postgres"),
        password=os.getenv("DB_PASSWORD", "postgres"),
        host=os.getenv("DB_HOST", "localhost"),
        port=os.getenv("DB_PORT", "5432"),
        name=os.getenv("DB_NAME", "thedope"),
    )


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/api/feed")
async def get_feed():
    conn = await asyncpg.connect(_dsn())
    try:
        rows = await conn.fetch(
            """
            SELECT id, slug, headline, category, tldr, delta,
                   image_url, article_count, first_published, last_updated
            FROM published_stories
            ORDER BY last_updated DESC
            LIMIT 50
            """
        )
        return [dict(r) for r in rows]
    finally:
        await conn.close()


@app.get("/api/story/{slug}")
async def get_story(slug: str):
    conn = await asyncpg.connect(_dsn())
    try:
        story = await conn.fetchrow(
            "SELECT * FROM published_stories WHERE slug = $1", slug
        )
        if not story:
            raise HTTPException(status_code=404, detail="Story not found")

        sources = await conn.fetch(
            """
            SELECT id, citation_number, url, title, outlet, author, published_at
            FROM story_sources
            WHERE story_id = $1
            ORDER BY citation_number
            """,
            story["id"],
        )

        updates = await conn.fetch(
            """
            SELECT id, delta, created_at
            FROM story_updates
            WHERE story_id = $1
            ORDER BY created_at DESC
            LIMIT 20
            """,
            story["id"],
        )

        return {
            "story": dict(story),
            "sources": [dict(s) for s in sources],
            "updates": [dict(u) for u in updates],
        }
    finally:
        await conn.close()


@app.post("/api/chat")
async def chat(body: dict):
    from fastapi.responses import StreamingResponse
    import httpx
    import json

    slug = body.get("slug", "")
    question = body.get("question", "")
    litellm_url = os.getenv("LITELLM_BASE_URL", "http://host.docker.internal:8000")
    model = os.getenv("LITELLM_MODEL", "openai/qwen3.6-27b")

    conn = await asyncpg.connect(_dsn())
    try:
        story = await conn.fetchrow(
            "SELECT headline, body FROM published_stories WHERE slug = $1", slug
        )
        context = f"{story['headline']}\n\n{story['body']}" if story else "No information available."
    finally:
        await conn.close()

    system = (
        "You are a sharp, knowledgeable friend explaining the news. "
        "Answer directly. Use real numbers and names. No hedging. "
        "If you don't know something, say so.\n\n"
        f"Story context:\n{context}"
    )

    async def stream():
        async with httpx.AsyncClient(timeout=60) as client:
            async with client.stream(
                "POST",
                f"{litellm_url}/v1/chat/completions",
                json={
                    "model": model,
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": question},
                    ],
                    "stream": True,
                    "temperature": 0.2,
                    "chat_template_kwargs": {"enable_thinking": False},
                },
            ) as resp:
                async for line in resp.aiter_lines():
                    if line.startswith("data: ") and line != "data: [DONE]":
                        try:
                            chunk = json.loads(line[6:])
                            token = chunk["choices"][0]["delta"].get("content", "")
                            if token:
                                yield f"data: {json.dumps({'token': token})}\n\n"
                        except Exception:
                            pass
        yield "data: [DONE]\n\n"

    return StreamingResponse(stream(), media_type="text/event-stream")
