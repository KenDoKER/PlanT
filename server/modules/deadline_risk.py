from collections import defaultdict
from datetime import datetime, time, timedelta

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert

from .dates import app_timezone
from .models import Activity, Project, RiskModel, RiskSample, Task, User
from .risk_network import THRESHOLD, evaluate, forward, train

HORIZON = 3
MIN_SAMPLES = 30


def capture(db, stamp):
    day = stamp.astimezone(app_timezone()).date()
    due = day + timedelta(days=HORIZON)
    tasks = db.scalars(
        select(Task)
        .join(User, User.id == Task.creator_id)
        .where(
            Task.due == due,
            Task.status != "done",
            User.demo.is_(False),
            ~select(RiskSample.task_id).where(
                RiskSample.task_id == Task.id, RiskSample.due == due
            ).exists(),
        )
    ).all()
    if not tasks:
        return

    entered = {}
    rescheduled = defaultdict(int)
    events = db.scalars(
        select(Activity)
        .where(Activity.task_id.in_([task.id for task in tasks]), Activity.task_change.is_not(None))
        .order_by(Activity.created, Activity.id)
    )
    for event in events:
        before, after = event.task_change["before"], event.task_change["after"]
        if before is None or before["status"] != after["status"]:
            entered[event.task_id] = event.created
        if before and before["due"] is not None and before["due"] != after["due"]:
            rescheduled[event.task_id] += 1

    workload = {
        (project_id, assignee_id): count
        for project_id, assignee_id, count in db.execute(
            select(Task.project_id, Task.assignee_id, func.count())
            .where(
                Task.project_id.in_({task.project_id for task in tasks}),
                Task.status.in_(("active", "review")),
                Task.assignee_id.is_not(None),
            )
            .group_by(Task.project_id, Task.assignee_id)
        )
    }
    rows = []
    for task in tasks:
        start = entered.get(task.id)
        age = max(0, (stamp - start).total_seconds() / 86400) if start else 0
        features = [
            float(task.status == "planned"),
            float(task.status == "review"),
            {"low": 0.0, "medium": 0.5, "high": 1.0}[task.priority],
            float(task.assignee_id is not None),
            min(age / 30, 1),
            float(start is not None),
            min(rescheduled[task.id] / 5, 1),
            min(workload.get((task.project_id, task.assignee_id), 0) / 10, 1),
        ]
        rows.append(dict(task_id=task.id, due=due, captured=stamp, features=features))
    for offset in range(0, len(rows), 500):
        db.execute(insert(RiskSample).values(rows[offset:offset + 500]).on_conflict_do_nothing())


def label_samples(db, day):
    zone = app_timezone()
    pending = db.scalars(select(RiskSample).where(RiskSample.late.is_(None), RiskSample.due < day))
    for sample in pending:
        cutoff = datetime.combine(sample.due + timedelta(days=1), time.min, tzinfo=zone)
        last_status = db.scalar(
            select(Activity.task_change["after"]["status"].as_string())
            .where(
                Activity.task_id == sample.task_id,
                Activity.task_change.is_not(None),
                Activity.created >= sample.captured,
                Activity.created < cutoff,
            )
            .order_by(Activity.created.desc(), Activity.id.desc())
            .limit(1)
        )
        sample.late = last_status != "done"


def fit_project(samples):
    """Keep the holdout chronological and use only labels available at its start."""
    if len(samples) < MIN_SAMPLES:
        return None, None
    zone = app_timezone()
    cutoff = samples[len(samples) * 4 // 5].captured.astimezone(zone).date()
    training = [(row.features, row.late) for row in samples if row.due < cutoff][-1000:]
    holdout = [
        (row.features, row.late)
        for row in samples
        if row.captured.astimezone(zone).date() >= cutoff
    ]
    if (
        len(training) < 20 or len(holdout) < 6
        or len({late for _, late in training}) < 2 or len({late for _, late in holdout}) < 2
    ):
        return None, None
    weights = train(training)
    return weights, {
        "training": len(training),
        "holdout": len(holdout),
        "network": evaluate(holdout, lambda values: forward(weights, values)[1] >= THRESHOLD),
        "baseline": evaluate(holdout, lambda values: values[0] == 1),
    }


def refresh_models(db):
    samples_by_project = defaultdict(dict)
    for project_id, sample in db.execute(
        select(Task.project_id, RiskSample)
        .join(Task)
        .where(RiskSample.late.is_not(None))
        .order_by(RiskSample.captured, RiskSample.task_id)
        .execution_options(yield_per=1000)
    ):
        samples_by_project[project_id].setdefault(sample.task_id, sample)
    for project_id, by_task in samples_by_project.items():
        model = db.get(RiskModel, project_id)
        if model and model.samples == len(by_task):
            continue
        if model is None:
            model = RiskModel(project_id=project_id)
            db.add(model)
        model.samples = len(by_task)
        model.weights, model.evaluation = fit_project(list(by_task.values()))


def report(db, project_ids, task_ids, day):
    models = {
        project.id: {
            "project_id": project.id,
            "samples": model.samples if model else 0,
            "evaluation": model.evaluation if model else None,
        }
        for project, model in db.execute(
            select(Project, RiskModel)
            .outerjoin(RiskModel)
            .where(Project.id.in_(project_ids))
            .order_by(Project.id)
        )
    }
    scores = []
    for sample, weights in db.execute(
        select(RiskSample, RiskModel.weights)
        .join(Task, Task.id == RiskSample.task_id)
        .join(RiskModel, RiskModel.project_id == Task.project_id)
        .where(
            Task.id.in_(task_ids.correlate(None)),
            Task.status != "done",
            Task.due == RiskSample.due,
            RiskSample.due == day + timedelta(days=HORIZON),
            RiskModel.weights.is_not(None),
        )
    ):
        score = forward(weights, sample.features)[1]
        if score >= THRESHOLD:
            scores.append({"task_id": sample.task_id, "score": score})
    return {
        "horizon": HORIZON,
        "min_samples": MIN_SAMPLES,
        "projects": list(models.values()),
        "flagged": sorted(scores, key=lambda row: (-row["score"], row["task_id"])),
    }
