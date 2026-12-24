import asyncio
import logging
from temporalio.client import Client
from temporalio.worker import Worker

from thedope.config import load_settings
from thedope.schema import init_schema, make_dsn
from thedope.workflows import NewsPipelineWorkflow
from thedope.activities.poller import poll_feeds_activity
from thedope.activities.fetch_fulltext import fetch_fulltext_activity
from thedope.activities.embedder import embed_items_activity
from thedope.activities.cluster import cluster_candidates_activity, prune_raw_items_activity
from thedope.activities.editorial import process_story_activity

logging.basicConfig(level=logging.INFO)
log = logging.getLogger(__name__)

TASK_QUEUE = "thedope-pipeline"


async def main() -> None:
    settings = load_settings()

    dsn = make_dsn(
        settings.db_host, settings.db_port,
        settings.db_name, settings.db_user, settings.db_password,
    )
    log.info("Initialising database schema...")
    await init_schema(dsn)
    log.info("Schema ready.")

    client = await Client.connect(settings.temporal_host)
    log.info(f"Connected to Temporal at {settings.temporal_host}")

    worker = Worker(
        client,
        task_queue=TASK_QUEUE,
        workflows=[NewsPipelineWorkflow],
        activities=[
            poll_feeds_activity,
            fetch_fulltext_activity,
            embed_items_activity,
            cluster_candidates_activity,
            prune_raw_items_activity,
            process_story_activity,
        ],
    )

    log.info(f"Worker listening on task queue: {TASK_QUEUE}")
    await worker.run()


if __name__ == "__main__":
    asyncio.run(main())
