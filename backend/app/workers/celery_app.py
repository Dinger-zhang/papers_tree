from celery import Celery
from app.config import CELERY_BROKER

app = Celery(
    "citation_graph",
    broker=CELERY_BROKER,
    backend='redis://localhost:6379/0',   # 如果需要结果存储，也建议加上
    include=['app.workers.tasks']          # 显式包含任务模块
)

app.conf.update(
    task_track_started=True,
    result_expires=3600,
)