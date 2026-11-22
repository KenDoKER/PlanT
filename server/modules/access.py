from sqlalchemy import select
from plant_core.http import Problem
from .models import Member, Project, Task


def member_of(req, team_id, owner=False):
    member = req.db.get(Member, (team_id, req.user.id))
    if not member:
        raise Problem(404, "Команда не найдена")
    if owner and member.role != "owner":
        raise Problem(403, "Изменять состав и проекты может руководитель")
    return member


def project_for(req, project_id, lock=False):
    query = (
        select(Project)
        .join(Member, Member.team_id == Project.team_id)
        .where(Project.id == project_id, Member.user_id == req.user.id)
    )
    project = req.db.scalar(query.with_for_update(of=Project) if lock else query)
    if not project:
        raise Problem(404, "Проект не найден")
    return project


def task_for(req, task_id, lock=False):
    project_id = req.db.scalar(select(Task.project_id).where(Task.id == task_id))
    project = project_for(req, project_id, lock)
    task = req.db.get(Task, task_id)
    return project, task
