import os

from sqlalchemy import func, select, text

from plant_core.http import Problem, route
from .access import member_of, project_for
from .dates import today
from .models import Activity, GoogleAccount, Member, Notice, Project, Task, Team, User
from .schemas import Invite, Named


def fields(item, names):
    return {name: getattr(item, name) for name in names.split()}


TASK_KEYS = "id project_id title description status priority assignee_id creator_id due position version checklist"


@route("GET", "/api/health", public=True)
def health(req):
    req.db.execute(text("SELECT 1"))
    return {"status": "ok"}


@route("GET", "/api/workspace")
def workspace(req):
    db, uid = req.db, req.user.id
    team_ids = select(Member.team_id).where(Member.user_id == uid)
    project_ids = select(Project.id).where(Project.team_id.in_(team_ids))
    teams = [
        fields(t, "id name")
        for t in db.scalars(select(Team).where(Team.id.in_(team_ids)).order_by(Team.id))
    ]
    members = [
        dict(**fields(u, "id name color"), team_id=m.team_id, role=m.role)
        for m, u in db.execute(
            select(Member, User)
            .join(User, User.id == Member.user_id)
            .where(Member.team_id.in_(team_ids))
            .order_by(User.id)
        )
    ]
    projects = [
        fields(p, "id team_id name color")
        for p in db.scalars(select(Project).where(Project.id.in_(project_ids)).order_by(Project.id))
    ]
    counts = dict(
        db.execute(
            select(Activity.task_id, func.count())
            .join(Task)
            .where(Task.project_id.in_(project_ids), Activity.kind == "comment")
            .group_by(Activity.task_id)
        ).all()
    )
    tasks = [
        dict(**fields(t, TASK_KEYS), comments=counts.get(t.id, 0))
        for t in db.scalars(
            select(Task).where(Task.project_id.in_(project_ids)).order_by(Task.position, Task.id)
        )
    ]
    notices = [
        fields(n, "id task_id kind body is_read created")
        for n in db.scalars(select(Notice).where(Notice.user_id == uid).order_by(Notice.id.desc()))
    ]
    account = db.get(GoogleAccount, uid)
    return dict(
        me=fields(req.user, "id name color demo"),
        teams=teams,
        members=members,
        projects=projects,
        tasks=tasks,
        notices=notices,
        today=today(),
        google_status=account.status if account else None,
        google_enabled=bool(os.getenv("GOOGLE_CLIENT_ID") and os.getenv("GOOGLE_CLIENT_SECRET")),
    )


@route("POST", "/api/teams")
def create_team(req):
    team = Team(name=Named.model_validate(req.body).name)
    req.db.add(team)
    req.db.flush()
    req.db.add(Member(team_id=team.id, user_id=req.user.id, role="owner"))
    return {"id": team.id}


@route("POST", "/api/teams/<team_id>/projects")
def create_project(req, team_id):
    member_of(req, team_id, owner=True)
    project = Project(team_id=team_id, name=Named.model_validate(req.body).name)
    req.db.add(project)
    req.db.flush()
    return {"id": project.id}


@route("DELETE", "/api/projects/<project_id>")
def delete_project(req, project_id):
    project = project_for(req, project_id, lock=True)
    member_of(req, project.team_id, owner=True)
    req.db.delete(project)
    return {"ok": True}


@route("POST", "/api/teams/<team_id>/members")
def add_member(req, team_id):
    member_of(req, team_id, owner=True)
    email = str(Invite.model_validate(req.body).email).lower()
    user = req.db.scalar(select(User).where(User.email == email, User.demo.is_(False)))
    if not user or req.user.demo:
        raise Problem(422, "Добавление доступно для зарегистрированных пользователей")
    req.db.add(Member(team_id=team_id, user_id=user.id, role="member"))
    return {"id": user.id}


@route("POST", "/api/notices/<notice_id>/read")
def read_notice(req, notice_id):
    notice = req.db.get(Notice, notice_id)
    if not notice or notice.user_id != req.user.id:
        raise Problem(404, "Уведомление не найдено")
    notice.is_read = True
    return {"ok": True}
