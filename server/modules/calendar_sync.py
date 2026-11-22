import json
import os
import secrets
from datetime import timedelta
from urllib.parse import urlencode
from uuid import uuid4

import httpx
from cryptography.fernet import Fernet
from sqlalchemy import delete, select

from plant_core.config import secret
from plant_core.db import Session
from plant_core.http import Problem, Reply, digest, route
from .models import CalendarEvent, GoogleAccount, OAuthState, Task, now

TOKEN_URL = "https://oauth2.googleapis.com/token"
EVENTS = "https://www.googleapis.com/calendar/v3/calendars/primary/events"


def client_config():
    return {
        "client_id": os.getenv("GOOGLE_CLIENT_ID", ""),
        "client_secret": os.getenv("GOOGLE_CLIENT_SECRET", ""),
    }


def redirect_uri():
    return os.environ["PUBLIC_URL"].rstrip("/") + "/api/calendar/google/callback"


@route("POST", "/api/calendar/google/connect")
def connect(req):
    if req.user.demo or not all(client_config().values()):
        raise Problem(422, "Для подключения нужны обычная учётная запись и настройки Google OAuth")
    if req.db.get(GoogleAccount, req.user.id):
        raise Problem(409, "Сначала отключите прежний календарь")
    state = secrets.token_urlsafe(32)
    req.db.add(
        OAuthState(
            key=digest(state), session_key=req.session.key, expires=now() + timedelta(minutes=10)
        )
    )
    params = dict(
        client_id=client_config()["client_id"],
        redirect_uri=redirect_uri(),
        response_type="code",
        access_type="offline",
        prompt="consent",
        state=state,
        scope="https://www.googleapis.com/auth/calendar.events.owned",
    )
    return {"url": "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode(params)}


@route("GET", "/api/calendar/google/callback")
def callback(req):
    key = digest(req.query.get("state", [""])[0])
    state = req.db.get(OAuthState, key, with_for_update=True)
    if not state or state.session_key != req.session.key or state.expires < now():
        raise Problem(400, "Срок запроса OAuth истёк")
    req.db.delete(state)
    result = "cancelled"
    if code := req.query.get("code", [""])[0]:
        response = httpx.post(
            TOKEN_URL,
            data=dict(
                **client_config(),
                code=code,
                redirect_uri=redirect_uri(),
                grant_type="authorization_code",
            ),
            timeout=12,
        )
        token = response.json().get("refresh_token") if response.is_success else None
        if token and not req.db.get(GoogleAccount, req.user.id):
            encrypted = Fernet(secret("TOKEN_KEY")).encrypt(token.encode()).decode()
            req.db.add(GoogleAccount(user_id=req.user.id, refresh_token=encrypted))
            result = "connected"
        else:
            result = "failed"
    return Reply({}, 303, {"location": "/calendar?google=" + result})


@route("POST", "/api/calendar/google/disconnect")
def disconnect(req):
    account = req.db.get(GoogleAccount, req.user.id, with_for_update=True)
    if account:
        req.db.delete(account)
        req.db.execute(delete(CalendarEvent).where(CalendarEvent.user_id == req.user.id))
    return {"ok": True}


def event_payload(task):
    return {
        "summary": f"PL-{task.id} · {task.title}",
        "start": {"date": task.due.isoformat()},
        "end": {"date": (task.due + timedelta(days=1)).isoformat()},
    }


def prepare_events(uid):
    # Reserve Google IDs durably before making network calls. A lost response can be retried.
    with Session.begin() as db:
        if not db.get(GoogleAccount, uid, with_for_update=True):
            return
        existing = set(
            db.scalars(select(CalendarEvent.task_id).where(CalendarEvent.user_id == uid))
        )
        scheduled = db.scalars(
            select(Task.id).where(
                Task.assignee_id == uid, Task.due.is_not(None), Task.status != "done"
            )
        )
        for task_id in set(scheduled) - existing:
            db.add(
                CalendarEvent(user_id=uid, task_id=task_id, external_id=uuid4().hex, fingerprint="")
            )


def send_event(client, event, task):
    url = f"{EVENTS}/{event.external_id}"
    if not task or task.status == "done" or task.due is None or task.assignee_id != event.user_id:
        response = client.delete(url)
        if response.status_code not in (404, 410):
            response.raise_for_status()
        return None
    payload = event_payload(task)
    fingerprint = digest(json.dumps(payload, sort_keys=True))
    if fingerprint == event.fingerprint:
        return fingerprint
    response = (
        client.post(EVENTS, json={"id": event.external_id, **payload})
        if not event.fingerprint
        else client.patch(url, json=payload)
    )
    if response.status_code == 409:
        response = client.patch(url, json=payload)
    response.raise_for_status()
    return fingerprint


def sync_account(uid):
    prepare_events(uid)
    with Session.begin() as db:
        account = db.get(GoogleAccount, uid, with_for_update=True)
        if not account:
            return
        token = Fernet(secret("TOKEN_KEY")).decrypt(account.refresh_token.encode()).decode()
        response = httpx.post(
            TOKEN_URL,
            data=dict(**client_config(), grant_type="refresh_token", refresh_token=token),
            timeout=10,
        )
        response.raise_for_status()
        with httpx.Client(
            headers={"Authorization": "Bearer " + response.json()["access_token"]}, timeout=10
        ) as client:
            for event in db.scalars(select(CalendarEvent).where(CalendarEvent.user_id == uid)):
                fingerprint = send_event(client, event, db.get(Task, event.task_id))
                if fingerprint is None:
                    db.delete(event)
                else:
                    event.fingerprint = fingerprint
        account.status = "synced"
