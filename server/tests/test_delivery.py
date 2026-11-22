from datetime import timedelta
from unittest.mock import MagicMock

import httpx
from cryptography.fernet import Fernet


def test_mail_delivery_and_google_projection(monkeypatch):
    import jobs
    from modules import calendar_sync as google
    from modules.dates import today
    from modules.models import (
        CalendarEvent,
        GoogleAccount,
        Member,
        Notice,
        Project,
        Task,
        Team,
        User,
    )
    from plant_core.db import Session

    key = Fernet.generate_key()
    monkeypatch.setenv("TOKEN_KEY", key.decode())
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "fixture")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "fixture")
    monkeypatch.setenv("SMTP_FROM", "plant@example.org")
    monkeypatch.setenv("SMTP_HOST", "smtp.test")
    smtp = MagicMock()
    monkeypatch.setattr(jobs.smtplib, "SMTP", smtp)

    with Session.begin() as db:
        user = User(name="Тест", email="delivery@example.org")
        team = Team(name="Доставка")
        db.add_all([user, team])
        db.flush()
        project = Project(name="Проект", team_id=team.id)
        db.add(project)
        db.add(Member(team_id=team.id, user_id=user.id, role="owner"))
        db.flush()
        task = Task(
            project_id=project.id,
            creator_id=user.id,
            assignee_id=user.id,
            title="Событие",
            due=today(),
        )
        db.add(task)
        db.flush()
        notice = Notice(
            user_id=user.id,
            task_id=task.id,
            body="Проверьте срок",
            kind="deadline",
            dedupe="delivery:test",
        )
        db.add(notice)
        db.add(
            GoogleAccount(user_id=user.id, refresh_token=Fernet(key).encrypt(b"refresh").decode())
        )
        db.flush()
        uid, tid, nid = user.id, task.id, notice.id

    jobs.send_email.run(nid)
    jobs.send_email.run(nid)
    sent = smtp.return_value.__enter__.return_value.send_message
    sent.assert_called_once()
    assert str(sent.call_args.args[0]["To"]) == "delivery@example.org"
    with Session() as db:
        assert db.get(Notice, nid).email_state == "sent"

    calls = []
    client_type = httpx.Client

    def provider(request):
        calls.append(request)
        return httpx.Response(200, json={"id": "accepted"})

    def token(url, data, timeout):
        assert data["refresh_token"] == "refresh"
        return httpx.Response(
            200, json={"access_token": "access"}, request=httpx.Request("POST", url)
        )

    monkeypatch.setattr(google.httpx, "post", token)
    monkeypatch.setattr(
        google.httpx,
        "Client",
        lambda **kwargs: client_type(transport=httpx.MockTransport(provider), **kwargs),
    )
    google.sync_account(uid)
    with Session() as db:
        external_id = db.get(CalendarEvent, (uid, tid)).external_id
    google.sync_account(uid)
    with Session.begin() as db:
        db.get(Task, tid).due = today() + timedelta(days=1)
    google.sync_account(uid)
    with Session.begin() as db:
        db.get(Task, tid).assignee_id = None
    google.sync_account(uid)
    assert [r.method for r in calls] == ["POST", "PATCH", "DELETE"]
    assert calls[1].url.path.endswith(external_id)
    with Session() as db:
        assert db.get(CalendarEvent, (uid, tid)) is None
        assert db.get(GoogleAccount, uid).status == "synced"
