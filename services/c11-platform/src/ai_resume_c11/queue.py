from celery import Celery

from .config import settings

result_backend = "cache+memory://" if settings.celery_task_always_eager else settings.redis_url
celery_app = Celery("ai_resume_optimizer", broker=settings.redis_url, backend=result_backend)
celery_app.conf.update(task_serializer="json", result_serializer="json", accept_content=["json"], task_track_started=True, task_acks_late=True, task_store_eager_result=True)
celery_app.conf.task_always_eager = settings.celery_task_always_eager
