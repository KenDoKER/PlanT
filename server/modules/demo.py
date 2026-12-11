from datetime import timedelta
from uuid import uuid4

from .accounts import start_workspace
from .models import Activity, Member, Notice, Project, Task, User, task_snapshot
from .dates import today


def fill_demo(db):
    key = uuid4().hex
    people = [
        User(name=name, email=f"{key}.{i}@demo.invalid", color=color, demo=True)
        for i, (name, color) in enumerate(
            [
                ("Алексей К.", "sage"),
                ("Мария С.", "peach"),
                ("Дмитрий К.", "gold"),
                ("Елена В.", "rose"),
            ]
        )
    ]
    db.add_all(people)
    owner = people[0]
    team, project = start_workspace(db, owner, "Команда продукта", "Разработка PlanT")
    db.add_all(Member(team_id=team.id, user_id=p.id, role="member") for p in people[1:])
    for name, color in (("Маркетинг", "peach"), ("Релиз 1.0", "gold")):
        db.add(Project(team_id=team.id, name=name, color=color))
    cards = [
        ("Права команды", "planned", "high", 2, 4, ["Описать роли", "Проверить доступ"]),
        ("Сборка Docker", "planned", "low", 3, 6, []),
        (
            "Kanban-доска",
            "active",
            "high",
            0,
            1,
            ["Спроектировать этапы", "Добавить перенос", "Проверить порядок"],
        ),
        (
            "Календарь",
            "active",
            "medium",
            1,
            2,
            ["Показать сроки", "Подключить календарь", "Обновить событие"],
        ),
        ("Уведомления", "review", "medium", 3, 0, ["Создать напоминания", "Проверить доставку"]),
        ("Карточка задачи", "review", "low", 0, -1, ["Согласовать поля", "Проверить форму"]),
        ("Авторизация", "done", "high", 2, -2, ["Вход", "Выход"]),
        ("Аналитика", "done", "medium", 0, -3, ["Собрать показатели", "Проверить сводку"]),
    ]
    for i, (title, status, priority, who, days, items) in enumerate(cards):
        task = Task(
            project_id=project.id,
            title=title,
            status=status,
            priority=priority,
            creator_id=owner.id,
            assignee_id=people[who].id,
            due=today() + timedelta(days=days),
            position=i,
            checklist=[
                {"text": s, "done": status == "done" or j == 0 and status != "planned"}
                for j, s in enumerate(items)
            ],
        )
        db.add(task)
        db.flush()
        db.add(
            Activity(
                task_id=task.id,
                author_id=owner.id,
                kind="created",
                body="Создана задача",
                task_change={"before": None, "after": task_snapshot(task)},
            )
        )
        if i == 2:
            db.add(
                Activity(
                    task_id=task.id,
                    author_id=people[1].id,
                    kind="comment",
                    body="Можно проверить перенос карточек между этапами.",
                )
            )
            db.add(
                Notice(
                    user_id=owner.id,
                    task_id=task.id,
                    kind="comment",
                    body="Мария С. оставила комментарий",
                    dedupe=f"demo:{task.id}",
                    email_state="skipped",
                )
            )
    return owner
