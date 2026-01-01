"""Task queue service using Redis Queue (RQ)."""

from typing import Any, Callable, Optional
from datetime import datetime, timedelta

from redis import Redis
from rq import Queue
from rq.job import Job

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class QueueService:
    """Task queue service for background jobs."""

    def __init__(self):
        self.redis = Redis.from_url(settings.REDIS_URL)
        self.queues = {
            "high": Queue("eurwb-high", connection=self.redis),
            "default": Queue("eurwb-default", connection=self.redis),
            "low": Queue("eurwb-low", connection=self.redis),
        }

    def enqueue(
        self,
        func: Callable,
        *args,
        queue: str = "default",
        job_timeout: int = 600,
        result_ttl: int = 86400,
        **kwargs,
    ) -> Job:
        """Enqueue a job for background processing."""
        q = self.queues.get(queue, self.queues["default"])
        job = q.enqueue(
            func,
            *args,
            job_timeout=job_timeout,
            result_ttl=result_ttl,
            **kwargs,
        )
        logger.info(
            "job_enqueued",
            job_id=job.id,
            queue=queue,
            func=func.__name__,
        )
        return job

    def enqueue_at(
        self,
        scheduled_time: datetime,
        func: Callable,
        *args,
        queue: str = "default",
        **kwargs,
    ) -> Job:
        """Schedule a job for a specific time."""
        q = self.queues.get(queue, self.queues["default"])
        job = q.enqueue_at(scheduled_time, func, *args, **kwargs)
        logger.info(
            "job_scheduled",
            job_id=job.id,
            queue=queue,
            func=func.__name__,
            scheduled_time=scheduled_time.isoformat(),
        )
        return job

    def enqueue_in(
        self,
        time_delta: timedelta,
        func: Callable,
        *args,
        queue: str = "default",
        **kwargs,
    ) -> Job:
        """Schedule a job after a delay."""
        q = self.queues.get(queue, self.queues["default"])
        job = q.enqueue_in(time_delta, func, *args, **kwargs)
        logger.info(
            "job_delayed",
            job_id=job.id,
            queue=queue,
            func=func.__name__,
            delay_seconds=time_delta.total_seconds(),
        )
        return job

    def get_job(self, job_id: str) -> Optional[Job]:
        """Get a job by ID."""
        return Job.fetch(job_id, connection=self.redis)

    def cancel_job(self, job_id: str) -> bool:
        """Cancel a job."""
        try:
            job = Job.fetch(job_id, connection=self.redis)
            job.cancel()
            logger.info("job_cancelled", job_id=job_id)
            return True
        except Exception as e:
            logger.error("job_cancel_error", job_id=job_id, error=str(e))
            return False

    def get_queue_stats(self) -> dict:
        """Get statistics for all queues."""
        stats = {}
        for name, queue in self.queues.items():
            stats[name] = {
                "queued": len(queue),
                "started": queue.started_job_registry.count,
                "finished": queue.finished_job_registry.count,
                "failed": queue.failed_job_registry.count,
            }
        return stats


_queue_service: Optional[QueueService] = None


def get_queue_service() -> QueueService:
    """Get queue service instance."""
    global _queue_service
    if _queue_service is None:
        _queue_service = QueueService()
    return _queue_service
