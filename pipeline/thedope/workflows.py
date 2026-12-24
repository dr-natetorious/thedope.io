from datetime import timedelta
from temporalio import workflow
from temporalio.common import RetryPolicy

with workflow.unsafe.imports_passed_through():
    from thedope.activities.poller import poll_feeds_activity
    from thedope.activities.fetch_fulltext import fetch_fulltext_activity
    from thedope.activities.embedder import embed_items_activity
    from thedope.activities.cluster import cluster_candidates_activity, prune_raw_items_activity
    from thedope.activities.editorial import process_story_activity

RETRY = RetryPolicy(maximum_attempts=3, initial_interval=timedelta(seconds=10))
RETRY_ONCE = RetryPolicy(maximum_attempts=1)


@workflow.defn
class NewsPipelineWorkflow:
    @workflow.run
    async def run(self) -> dict:
        items_polled = await workflow.execute_activity(
            poll_feeds_activity,
            schedule_to_close_timeout=timedelta(minutes=10),
            retry_policy=RETRY,
        )

        await workflow.execute_activity(
            fetch_fulltext_activity,
            schedule_to_close_timeout=timedelta(minutes=20),
            retry_policy=RETRY,
        )

        await workflow.execute_activity(
            embed_items_activity,
            schedule_to_close_timeout=timedelta(minutes=30),
            retry_policy=RETRY,
        )

        clusters = await workflow.execute_activity(
            cluster_candidates_activity,
            schedule_to_close_timeout=timedelta(minutes=15),
            retry_policy=RETRY,
        )

        stories_published = 0
        for cluster in clusters:
            published = await workflow.execute_activity(
                process_story_activity,
                cluster,
                schedule_to_close_timeout=timedelta(minutes=8),
                retry_policy=RETRY_ONCE,
            )
            if published:
                stories_published += 1

        await workflow.execute_activity(
            prune_raw_items_activity,
            schedule_to_close_timeout=timedelta(minutes=5),
            retry_policy=RETRY,
        )

        return {
            "items_polled": items_polled,
            "clusters": len(clusters),
            "stories_published": stories_published,
        }
