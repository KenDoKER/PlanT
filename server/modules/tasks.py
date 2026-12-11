from sqlalchemy import func, select

from plant_core.http import Problem, route
from .access import project_for, task_for
from .models import Activity, Member, Notice, Task, task_snapshot
from .schemas import Comment, Move, STATUS_NAMES, TaskFields, TaskUpdate
from .workspace import fields


def log_change(req, task, kind, message, previous=None, *, task_change=None):
    if getattr(req, "via_assistant", False):
        message = f"Через ИИ-ассистента: {message}"
    event = Activity(
        task_id=task.id, author_id=req.user.id, kind=kind, body=message, task_change=task_change
    )
    req.db.add(event)
    req.db.flush()
    for uid in {task.creator_id, task.assignee_id, previous} - {None, req.user.id}:
        req.db.add(
            Notice(
                user_id=uid,
                task_id=task.id,
                kind=kind,
                body=f"{req.user.name} · {message}",
                dedupe=f"event:{event.id}:{uid}",
            )
        )


def check_assignee(req, project, uid):
    if uid and not req.db.get(Member, (project.team_id, uid)):
        raise Problem(422, "Исполнитель должен состоять в команде проекта")


def check_version(task, version):
    if version != task.version:
        raise Problem(409, "Задача уже изменилась. Откройте её заново")


def next_position(db, project_id, status):
    highest = db.scalar(
        select(func.max(Task.position)).where(Task.project_id == project_id, Task.status == status)
    )
    return 0 if highest is None else highest + 1


@route("POST", "/api/projects/<project_id>/tasks")
def create_task(req, project_id):
    data = TaskFields.model_validate(req.body)
    project = project_for(req, project_id, lock=True)
    check_assignee(req, project, data.assignee_id)
    task = Task(
        **data.model_dump(),
        project_id=project_id,
        creator_id=req.user.id,
        position=next_position(req.db, project_id, data.status),
    )
    req.db.add(task)
    req.db.flush()
    log_change(
        req,
        task,
        "assigned" if data.assignee_id else "created",
        "Создана задача",
        task_change={"before": None, "after": task_snapshot(task)},
    )
    return {"id": task.id}


@route("PUT", "/api/tasks/<task_id>")
def edit_task(req, task_id):
    data = TaskUpdate.model_validate(req.body)
    project, task = task_for(req, task_id, lock=True)
    check_version(task, data.version)
    check_assignee(req, project, data.assignee_id)
    changes = {
        k: v for k, v in data.model_dump(exclude={"version"}).items() if getattr(task, k) != v
    }
    if changes:
        before = task_snapshot(task)
        previous = task.assignee_id
        message = "Обновлены поля задачи"
        if "status" in changes:
            task.position = next_position(req.db, project.id, data.status)
            message = f"{STATUS_NAMES[task.status]} → {STATUS_NAMES[data.status]}"
        if "assignee_id" in changes:
            message = "Изменён исполнитель"
        for key, value in changes.items():
            setattr(task, key, value)
        task.version += 1
        after = task_snapshot(task)
        log_change(
            req,
            task,
            "assigned" if "assignee_id" in changes else "changed",
            message,
            previous,
            task_change={"before": before, "after": after} if before != after else None,
        )
    return {"id": task.id, "version": task.version}


@route("POST", "/api/tasks/<task_id>/move")
def move_task(req, task_id):
    data = Move.model_validate(req.body)
    project, task = task_for(req, task_id, lock=True)
    check_version(task, data.version)
    target = list(
        req.db.scalars(
            select(Task)
            .where(Task.project_id == project.id, Task.status == data.status, Task.id != task.id)
            .order_by(Task.position, Task.id)
        )
    )
    ids = [row.id for row in target]
    if data.before_id is not None and data.before_id not in ids:
        raise Problem(409, "Положение карточки изменилось")
    target.insert(ids.index(data.before_id) if data.before_id else len(ids), task)
    message = (
        "Изменён порядок"
        if task.status == data.status
        else f"{STATUS_NAMES[task.status]} → {STATUS_NAMES[data.status]}"
    )
    before = task_snapshot(task)
    task.status = data.status
    for position, row in enumerate(target):
        row.position = position
    task.version += 1
    change = (
        {"before": before, "after": task_snapshot(task)} if before["status"] != task.status else None
    )
    log_change(req, task, "changed", message, task_change=change)
    return {"id": task.id, "version": task.version}


@route("GET", "/api/tasks/<task_id>/activity")
def activity(req, task_id):
    task_for(req, task_id)
    return [
        fields(row, "id author_id kind body created")
        for row in req.db.scalars(
            select(Activity).where(Activity.task_id == task_id).order_by(Activity.id.desc())
        )
    ]


@route("POST", "/api/tasks/<task_id>/comments")
def comment(req, task_id):
    _, task = task_for(req, task_id, lock=True)
    log_change(req, task, "comment", Comment.model_validate(req.body).body)
    return {"id": task.id}
