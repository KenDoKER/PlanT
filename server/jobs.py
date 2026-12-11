import os
import smtplib
from datetime import timedelta
from email.message import EmailMessage

from celery import Celery
from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert

from modules.calendar_sync import sync_account
from modules.dates import app_timezone, today
from modules.deadline_risk import capture, label_samples, refresh_models
from modules.models import AssistantProposal, GoogleAccount, Login, Notice, OAuthState, Task, User, now
from plant_core.db import Session

celery = Celery("plant", broker=os.getenv("BROKER_URL", "redis://valkey:6379/0"))
celery.conf.update(
    timezone=os.getenv("APP_TIMEZONE", "Europe/Moscow"),
    task_ignore_result=True,
    beat_schedule={
        "deadlines": {"task": "plant.deadlines", "schedule": 60.0},
        "deliver": {"task": "plant.deliver", "schedule": 60.0},
        "calendar": {"task": "plant.calendars", "schedule": 120.0},
        "deadline-risk": {"task": "plant.deadline_risk", "schedule": 900.0},
    },
)


@celery.task(name="plant.deadline_risk")
def deadline_risk():
    with Session.begin() as db:
        db.connection(execution_options={"isolation_level": "REPEATABLE READ"})
        if not db.scalar(select(func.pg_try_advisory_xact_lock(17193, 1))):
            return
        stamp = db.scalar(select(func.transaction_timestamp()))
        capture(db, stamp)
        label_samples(db, stamp.astimezone(app_timezone()).date())
        refresh_models(db)


@celery.task(name="plant.deadlines")
def deadlines():
    day = today()
    with Session.begin() as db:
        db.execute(delete(OAuthState).where(OAuthState.expires < now()))
        db.execute(delete(Login).where(Login.expires < now()))
        db.execute(delete(AssistantProposal).where(AssistantProposal.expires < now() - timedelta(days=1)))
        query = select(Task).where(
            Task.due <= day + timedelta(days=1),
            Task.status != "done",
            Task.assignee_id.is_not(None),
        )
        for task in db.scalars(query):
            kind = "overdue" if task.due < day else "deadline"
            message = "Срок задачи прошёл" if kind == "overdue" else "Приближается срок задачи"
            key = f"{kind}:{task.id}:{task.due}:{task.assignee_id}"
            db.execute(
                insert(Notice)
                .values(
                    user_id=task.assignee_id, task_id=task.id, body=message, kind=kind, dedupe=key
                )
                .on_conflict_do_nothing(index_elements=["dedupe"])
            )


@celery.task(name="plant.deliver")
def deliver():
    if not os.getenv("SMTP_HOST"):
        return
    with Session() as db:
        ids = db.scalars(
            select(Notice.id).where(Notice.email_state == "pending").order_by(Notice.id).limit(100)
        ).all()
    for notice_id in ids:
        send_email.delay(notice_id)


@celery.task(
    name="plant.email",
    autoretry_for=(OSError, smtplib.SMTPException),
    retry_backoff=True,
    max_retries=4,
)
def send_email(notice_id):
    with Session.begin() as db:
        notice = db.get(Notice, notice_id, with_for_update=True)
        if not notice or notice.email_state != "pending":
            return
        user = db.get(User, notice.user_id)
        if user.demo:
            notice.email_state = "skipped"
            return
        task = db.get(Task, notice.task_id)
        msg = EmailMessage()
        msg["To"], msg["From"] = user.email, os.environ["SMTP_FROM"]
        msg["Subject"] = f"PlanT · PL-{task.id}"
        msg["Message-ID"] = f"<plant-{notice.id}@{msg['From'].addresses[0].domain}>"
        msg.set_content(f"{task.title}\n\n{notice.body}")
        with smtplib.SMTP(
            os.environ["SMTP_HOST"], int(os.getenv("SMTP_PORT", "587")), timeout=10
        ) as smtp:
            if os.getenv("SMTP_STARTTLS", "true").lower() == "true":
                import ssl

                smtp.starttls(context=ssl.create_default_context())
            if os.getenv("SMTP_USER"):
                smtp.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
            smtp.send_message(msg)
        notice.email_state = "sent"


@celery.task(name="plant.calendars")
def calendars():
    with Session() as db:
        for uid in db.scalars(select(GoogleAccount.user_id)):
            sync_google.delay(uid)


@celery.task(name="plant.google", bind=True, max_retries=3)
def sync_google(self, uid):
    try:
        sync_account(uid)
    except Exception:
        with Session.begin() as db:
            account = db.get(GoogleAccount, uid)
            if account:
                account.status = "retry"
        raise self.retry(
            exc=RuntimeError("Calendar provider unavailable"),
            countdown=60 * (1 + self.request.retries),
        )
