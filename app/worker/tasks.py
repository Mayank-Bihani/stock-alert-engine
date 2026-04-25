from celery import Celery
from dotenv import load_dotenv
import os

load_dotenv()

celery_app = Celery(
    "worker",
    broker=os.getenv("CELERY_BROKER_URL"),
    backend=os.getenv("CELERY_RESULT_BACKEND")
)

celery_app.conf.beat_schedule = {
    "evaluate-alerts-every-60s": {
        "task": "app.worker.tasks.run_alert_evaluation",
        "schedule": 15.0,
    }
}

celery_app.conf.timezone = "UTC"


@celery_app.task(name="app.worker.tasks.run_alert_evaluation")
def run_alert_evaluation():
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import sessionmaker
    from app.services.sync_alert_engine import evaluate_alerts_sync

    engine = create_engine(os.getenv("SYNC_DATABASE_URL"))
    Session = sessionmaker(bind=engine)
    with Session() as session:
        evaluate_alerts_sync(session)