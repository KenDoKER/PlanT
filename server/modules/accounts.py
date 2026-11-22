import secrets
from datetime import timedelta

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from sqlalchemy import select

from plant_core.config import secure_cookie
from plant_core.http import Problem, Reply, digest, route
from .models import Login, Member, Project, Team, User, now
from .schemas import Credentials, Registration

hasher = PasswordHasher()
DUMMY_HASH = hasher.hash(secrets.token_hex(20))


def session_reply(db, user):
    token = secrets.token_urlsafe(40)
    db.add(Login(key=digest(token), user_id=user.id, expires=now() + timedelta(days=14)))
    attributes = "; Path=/; HttpOnly; SameSite=Lax" + ("; Secure" if secure_cookie() else "")
    return Reply(
        {"id": user.id},
        headers={"set-cookie": f"plant_session={token}; Max-Age=1209600{attributes}"},
    )


def start_workspace(db, user, team_name, project_name):
    db.flush()
    team = Team(name=team_name)
    db.add(team)
    db.flush()
    db.add(Member(team_id=team.id, user_id=user.id, role="owner"))
    project = Project(team_id=team.id, name=project_name)
    db.add(project)
    db.flush()
    return team, project


@route("POST", "/api/auth/register", public=True)
def register(req):
    data = Registration.model_validate(req.body)
    user = User(
        name=data.name, email=str(data.email).lower(), password_hash=hasher.hash(data.password)
    )
    req.db.add(user)
    start_workspace(req.db, user, "Моя команда", "Первый проект")
    return session_reply(req.db, user)


@route("POST", "/api/auth/login", public=True)
def login(req):
    data = Credentials.model_validate(req.body)
    user = req.db.scalar(select(User).where(User.email == str(data.email).lower()))
    try:
        hasher.verify(
            user.password_hash if user and user.password_hash else DUMMY_HASH, data.password
        )
    except VerifyMismatchError:
        raise Problem(401, "Проверьте почту и пароль")
    if not user or not user.password_hash:
        raise Problem(401, "Проверьте почту и пароль")
    return session_reply(req.db, user)


@route("POST", "/api/auth/logout")
def logout(req):
    req.db.delete(req.session)
    return Reply(
        {"ok": True},
        headers={"set-cookie": "plant_session=; Path=/; Max-Age=0; HttpOnly; SameSite=Lax"},
    )


@route("POST", "/api/auth/demo", public=True)
def demo(req):
    from .demo import fill_demo

    return session_reply(req.db, fill_demo(req.db))
