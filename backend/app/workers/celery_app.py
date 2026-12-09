from __future__ import annotations

from celery import Celery
from kombu.entity import Queue

from app.core.config.settings import get_settings
from app.services.jobs.states import JobQueue

settings = get_settings()

celery_app = Celery("synora", broker=settings.redis_url, backend=None)
celery_app.conf.update(
    task_queues=[Queue(queue.value, queue_arguments={"x-max-priority": 10}) for queue in JobQueue],
    task_default_queue=JobQueue.AUDIO.value,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    task_time_limit=6 * 3600,
    task_soft_time_limit=6 * 3600 - 60,
    task_always_eager=settings.celery_task_always_eager,
    broker_connection_retry_on_startup=True,
    broker_transport_options={
        "priority_steps": list(range(10)),
        "queue_order_strategy": "priority",
    },
    worker_hijack_root_logger=False,
    include=["app.workers.tasks.runner"],
)
