from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from sqlalchemy import select


def test_snapshot_freezes_deadline_and_uses_status_at_end_of_day(monkeypatch):
    from modules.deadline_risk import capture, label_samples, report
    from modules.models import Activity, Project, RiskModel, RiskSample, Task, Team, User
    from modules.risk_network import HIDDEN, INPUTS
    from plant_core.db import Session

    monkeypatch.setenv("APP_TIMEZONE", "UTC")
    stamp = datetime(2026, 9, 1, 12, tzinfo=timezone.utc)
    due = (stamp + timedelta(days=3)).date()
    with Session.begin() as db:
        user = User(name="Маша", email="risk-test@example.org")
        team = Team(name="Риски")
        db.add_all([user, team])
        db.flush()
        project = Project(name="Сроки", team_id=team.id)
        db.add(project)
        db.flush()
        task = Task(title="Задача", project_id=project.id, creator_id=user.id, due=due)
        db.add(task)
        db.flush()
        capture(db, stamp)
        capture(db, stamp + timedelta(hours=1))
        sample = db.scalars(select(RiskSample).where(RiskSample.task_id == task.id)).one()
        assert sample.captured == stamp and len(sample.features) == INPUTS

        model = RiskModel(project_id=project.id, samples=40, weights={
            "hidden": [[0] * INPUTS for _ in range(HIDDEN)],
            "hidden_bias": [0] * HIDDEN, "output": [0] * HIDDEN, "bias": 1,
        })
        db.add(model)
        db.flush()
        projects = select(Project.id).where(Project.id == project.id)
        tasks = select(Task.id).where(Task.project_id.in_(projects))
        assert report(db, projects, tasks, stamp.date())["flagged"][0]["task_id"] == task.id
        assert report(db, projects, tasks, stamp.date() + timedelta(days=1))["flagged"] == []

        task.due = due + timedelta(days=5)
        for days, status in [(2, "done"), (4, "active")]:
            db.add(Activity(
                task_id=task.id, author_id=user.id, kind="changed", body="Статус изменён",
                created=stamp + timedelta(days=days), task_change={"after": {"status": status}},
            ))
        db.flush()
        label_samples(db, due + timedelta(days=1))
        assert sample.late is False
        assert report(db, projects, tasks, stamp.date())["flagged"] == []


def test_network_learns_and_is_measured_on_later_tasks(monkeypatch):
    from modules.deadline_risk import fit_project
    from modules.risk_network import forward

    monkeypatch.setenv("APP_TIMEZONE", "UTC")
    first = datetime(2026, 6, 1, tzinfo=timezone.utc)
    samples = []
    for index in range(50):
        late = index % 2 == 0
        captured = first + timedelta(days=index)
        samples.append(SimpleNamespace(
            captured=captured, due=(captured + timedelta(days=3)).date(),
            features=[0, 0, float(late), 0, 0, 0, 0, 0], late=late,
        ))
    assert fit_project(samples[:10]) == (None, None)
    weights, evaluation = fit_project(samples)
    assert evaluation["training"] == 37 and evaluation["holdout"] == 10
    assert evaluation["network"] == {"precision": 1.0, "recall": 1.0}
    assert evaluation["baseline"] == {"precision": None, "recall": 0.0}
    assert forward(weights, samples[0].features)[1] > forward(weights, samples[1].features)[1]
