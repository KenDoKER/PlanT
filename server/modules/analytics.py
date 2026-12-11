from collections import defaultdict
from datetime import timedelta
from math import ceil
from statistics import median

from pydantic import BaseModel, Field
from sqlalchemy import and_, or_, select

from plant_core.http import route
from .dates import app_timezone, today
from .deadline_risk import report
from .models import Activity, Member, Project, Task
from .schemas import Priority


class Filters(BaseModel):
    project_id: int | None = Field(default=None, gt=0)
    assignee_id: int | None = Field(default=None, ge=0)
    priority: Priority | None = None


def summarize(events, day, zone):
    monday = day - timedelta(days=day.weekday())
    starts = [monday - timedelta(weeks=offset) for offset in range(7, -1, -1)]
    weeks = {
        start: {"start": start, "created": 0, "completed": 0, "dated": 0, "on_time": 0}
        for start in starts
    }
    entered = {}
    durations = defaultdict(list)
    details = {
        "review_returns": defaultdict(int),
        "reopened": defaultdict(int),
        "late_completions": defaultdict(int),
    }
    done_at_start = set()
    done_in_period = set()
    review_exits = 0
    for event in events:
        local_day = event.created.astimezone(zone).date()
        week = weeks.get(local_day - timedelta(days=local_day.weekday()))
        change = event.task_change
        if not change:
            if week:
                week["created"] += 1
            continue

        before, after = change["before"], change["after"]
        previous = before["status"] if before else None
        status = after["status"]
        if before is None and week:
            week["created"] += 1
        if status == previous:
            continue

        start = entered.get(event.task_id)
        if week and start is not None and start[0] == previous:
            durations[previous].append((event.created - start[1]).total_seconds() / 3600)
        entered[event.task_id] = (status, event.created)
        if not week:
            if local_day < starts[0]:
                if status == "done":
                    done_at_start.add(event.task_id)
                else:
                    done_at_start.discard(event.task_id)
            continue
        if status == "done":
            done_in_period.add(event.task_id)
            week["completed"] += 1
            if after["due"]:
                week["dated"] += 1
                if local_day.isoformat() <= after["due"]:
                    week["on_time"] += 1
                else:
                    details["late_completions"][event.task_id] += 1
        if previous == "review":
            review_exits += 1
            if status == "active":
                details["review_returns"][event.task_id] += 1
        if previous == "done":
            done_in_period.add(event.task_id)
            details["reopened"][event.task_id] += 1

    return {
        "weeks": list(weeks.values()),
        "review_exits": review_exits,
        "done_tasks": len(done_at_start | done_in_period),
        "durations": {
            status: {
                "samples": len(values),
                "median": median(values),
                "p90": sorted(values)[ceil(0.9 * len(values)) - 1],
            }
            for status, values in durations.items()
        },
        **details,
    }


@route("GET", "/api/analytics")
def analytics(req):
    filters = Filters.model_validate({key: values[0] for key, values in req.query.items()})
    teams = select(Member.team_id).where(Member.user_id == req.user.id)
    projects = select(Project.id).where(Project.team_id.in_(teams))
    if filters.project_id is not None:
        projects = projects.where(Project.id == filters.project_id)
    tasks = select(Task.id).where(Task.project_id.in_(projects))
    if filters.assignee_id == 0:
        tasks = tasks.where(Task.assignee_id.is_(None))
    elif filters.assignee_id is not None:
        tasks = tasks.where(Task.assignee_id == filters.assignee_id)
    if filters.priority is not None:
        tasks = tasks.where(Task.priority == filters.priority)
    query = (
        select(Activity)
        .where(
            Activity.task_id.in_(tasks),
            or_(
                Activity.task_change.is_not(None),
                and_(Activity.kind.in_(("created", "assigned")), Activity.body == "Создана задача"),
            ),
        )
    )
    events = req.db.scalars(
        query.order_by(Activity.created, Activity.id).execution_options(yield_per=1000)
    )
    day = today()
    result = summarize(events, day, app_timezone())
    result["deadline_risk"] = report(req.db, projects, tasks, day)
    return result
