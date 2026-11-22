"""ASGI adapter. Each HTTP handler runs inside one database transaction."""

import asyncio
import hashlib
import json
import logging
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from http.cookies import SimpleCookie
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit

from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError

from modules.models import Login, User
from .db import Session

log = logging.getLogger("plant")
routes = []
MAX_BODY = 128 * 1024


class Problem(Exception):
    def __init__(self, status: int, message: str):
        self.status = status
        super().__init__(message)


@dataclass
class Reply:
    data: object = None
    status: int = 200
    headers: dict = field(default_factory=dict)


def route(method: str, path: str, *, public: bool = False):
    def register(handler):
        pattern = re.sub(r"<(\w+)>", r"(?P<\1>[1-9][0-9]{0,8})", path)
        routes.append((method, re.compile(pattern), public, handler))
        return handler

    return register


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def dispatch(method, path, headers, query, raw):
    for verb, pattern, public, handler in routes:
        match = pattern.fullmatch(path)
        if verb != method or not match:
            continue
        if method != "GET":
            origin = headers.get("origin")
            if origin and urlsplit(origin).netloc != headers.get("host"):
                raise Problem(403, "Источник запроса не совпадает с адресом PlanT")
            if headers.get("content-type", "").split(";")[0] != "application/json":
                raise Problem(415, "Требуется application/json")
        body = json.loads(raw or b"{}")
        if not isinstance(body, dict):
            raise Problem(422, "Ожидается объект JSON")
        cookies = SimpleCookie()
        cookies.load(headers.get("cookie", ""))
        token = cookies.get("plant_session")
        with Session.begin() as db:
            key = digest(token.value) if token else None
            session = db.get(Login, key) if key else None
            user = (
                db.get(User, session.user_id)
                if session and session.expires > datetime.now(timezone.utc)
                else None
            )
            if not public and not user:
                raise Problem(401, "Войдите в рабочее пространство")
            request = SimpleNamespace(
                db=db, user=user, session=session, body=body, query=parse_qs(query)
            )
            result = handler(request, **{k: int(v) for k, v in match.groupdict().items()})
            return result if isinstance(result, Reply) else Reply(result)
    raise Problem(404, "Адрес не найден")


def json_value(value):
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    raise TypeError("Unsupported API value")


async def application(scope, receive, send):
    if scope["type"] != "http":
        return
    try:
        raw = bytearray()
        while True:
            event = await receive()
            if event["type"] == "http.disconnect":
                return
            raw.extend(event.get("body", b""))
            if len(raw) > MAX_BODY:
                raise Problem(413, "Запрос слишком большой")
            if not event.get("more_body"):
                break
        headers = {k.decode("latin1"): v.decode("latin1") for k, v in scope["headers"]}
        reply = await asyncio.to_thread(
            dispatch,
            scope["method"],
            scope["path"],
            headers,
            scope["query_string"].decode(),
            bytes(raw),
        )
    except Problem as error:
        reply = Reply({"error": str(error)}, error.status)
    except (ValidationError, UnicodeError, json.JSONDecodeError):
        reply = Reply({"error": "Проверьте значения полей формы"}, 422)
    except IntegrityError:
        reply = Reply({"error": "Запись уже существует или связана с другими данными"}, 409)
    except Exception:
        log.exception("Request failed", exc_info=False)
        reply = Reply({"error": "Сервис временно недоступен"}, 500)
    payload = json.dumps(reply.data, default=json_value, ensure_ascii=False).encode()
    headers = {
        "content-type": "application/json; charset=utf-8",
        "cache-control": "no-store",
        **reply.headers,
    }
    await send(
        {
            "type": "http.response.start",
            "status": reply.status,
            "headers": [(k.encode(), v.encode("latin1")) for k, v in headers.items()],
        }
    )
    await send({"type": "http.response.body", "body": payload})
