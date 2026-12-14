import asyncio
from datetime import timedelta
from uuid import uuid4

import httpx


def test_project_workflow():
    asyncio.run(workflow())


async def workflow():
    from app import application
    from jobs import deadlines
    from modules.dates import today
    from modules.models import AssistantProposal, CalendarEvent, RiskModel, RiskSample, now
    from plant_core.db import Session

    def client():
        return httpx.AsyncClient(
            transport=httpx.ASGITransport(app=application), base_url="http://plant.test"
        )

    async with client() as lead, client() as colleague, client() as outsider:
        assert (await lead.get("/api/workspace")).status_code == 401
        key = uuid4().hex
        people = []
        for actor, name in [(lead, "Лена"), (colleague, "Олег"), (outsider, "Анна")]:
            email = f"{key}{len(people)}@example.org"
            result = await actor.post(
                "/api/auth/register", json={"email": email, "name": name, "password": key}
            )
            assert result.status_code == 200, result.text
            people.append((result.json()["id"], email))
        first = (await lead.get("/api/workspace")).json()
        team, project = first["teams"][0]["id"], first["projects"][0]["id"]
        uid, email = people[1]
        tasks_url = f"/api/projects/{project}/tasks"
        assert (
            await lead.post(tasks_url, json={"title": " ", "status": "active"})
        ).status_code == 422
        assert (
            await lead.post(tasks_url, json={"title": "Срок", "assignee_id": uid})
        ).status_code == 422
        assert (
            await lead.post(f"/api/teams/{team}/members", json={"email": email})
        ).status_code == 200
        assert (
            await colleague.post(f"/api/teams/{team}/projects", json={"name": "Другой"})
        ).status_code == 403
        payload = {
            "title": "Проверить календарь",
            "assignee_id": uid,
            "due": today().isoformat(),
            "checklist": [{"text": "Проверка", "done": False}],
        }
        task_id = (await lead.post(tasks_url, json=payload)).json()["id"]
        task_url = f"/api/tasks/{task_id}"
        assert (await outsider.get(task_url + "/activity")).status_code == 404
        assert (await outsider.get("/api/workspace")).json()["tasks"] == []
        assert (
            await colleague.post(task_url + "/move", json={"status": "active", "version": 1})
        ).status_code == 200
        assert (
            await colleague.post(task_url + "/move", json={"status": "done", "version": 1})
        ).status_code == 409
        payload.update(status="active", due=(today() + timedelta(days=1)).isoformat(), version=2)
        payload["checklist"][0]["done"] = True
        assert (await lead.put(task_url, json=payload)).status_code == 200
        assert (
            await colleague.post(task_url + "/comments", json={"body": "Срок согласован"})
        ).status_code == 200
        events = (await lead.get(task_url + "/activity")).json()
        assert events[0]["body"] == "Срок согласован"
        deadlines.run()
        deadlines.run()
        state = (await colleague.get("/api/workspace")).json()
        task = next(t for t in state["tasks"] if t["id"] == task_id)
        assert (task["status"], task["due"], task["comments"], task["checklist"][0]["done"]) == (
            "active",
            payload["due"],
            1,
            True,
        )
        notices = [n for n in state["notices"] if n["task_id"] == task_id]
        assert sum(n["kind"] == "deadline" for n in notices) == 1
        notice_url = f"/api/notices/{notices[0]['id']}/read"
        assert (await outsider.post(notice_url, json={})).status_code == 404
        assert (await colleague.post(notice_url, json={})).status_code == 200
        payload.update(status="done", assignee_id=None, version=3)
        assert (await lead.put(task_url, json=payload)).status_code == 200
        assert (
            await lead.post(task_url + "/move", json={"status": "active", "version": 4})
        ).status_code == 200
        filters = {"project_id": project, "assignee_id": 0}
        metrics = (await colleague.get("/api/analytics", params=filters)).json()
        assert metrics["weeks"][-1] == {
            "start": (today() - timedelta(days=today().weekday())).isoformat(),
            "created": 1, "completed": 1, "dated": 1, "on_time": 1,
        }
        assert metrics["reopened"] == {str(task_id): 1}
        assert metrics["deadline_risk"]["projects"][0]["project_id"] == project
        assert metrics["durations"]["active"]["samples"] == 1
        foreign = (await outsider.get("/api/analytics", params=filters)).json()
        assert foreign["weeks"][-1]["created"] == 0
        assert foreign["reopened"] == {}
        assert foreign["deadline_risk"]["projects"] == []
        assert (await colleague.post("/api/auth/logout", json={})).status_code == 200
        assert (await colleague.get("/api/workspace")).status_code == 401
        assert (
            await colleague.post("/api/auth/login", json={"email": email, "password": key})
        ).status_code == 200

        project_url = f"/api/projects/{project}"
        survivor = await lead.post(f"/api/teams/{team}/projects", json={"name": "Остаётся"})
        assert survivor.status_code == 200
        assert (await colleague.request("DELETE", project_url, json={})).status_code == 403
        assert (await outsider.request("DELETE", project_url, json={})).status_code == 404
        due = today()
        with Session.begin() as db:
            proposal = AssistantProposal(
                project_id=project, user_id=uid, expires=now(), action={}, result_id=task_id
            )
            db.add_all([
                proposal,
                RiskModel(project_id=project, samples=1),
                RiskSample(task_id=task_id, due=due, captured=now(), features=[], late=True),
                CalendarEvent(user_id=uid, task_id=task_id, external_id="calendar-test", fingerprint=""),
            ])
            db.flush()
            proposal_id = proposal.id

        assert (await lead.request("DELETE", project_url, json={})).json() == {"ok": True}
        assert (await lead.request("DELETE", project_url, json={})).status_code == 404
        state = (await colleague.get("/api/workspace")).json()
        assert any(p["id"] == survivor.json()["id"] for p in state["projects"])
        assert all(p["id"] != project for p in state["projects"])
        assert all(t["id"] != task_id for t in state["tasks"])
        assert all(n["task_id"] != task_id for n in state["notices"])
        assert (await lead.get(task_url + "/activity")).status_code == 404
        with Session() as db:
            assert db.get(AssistantProposal, proposal_id) is None
            assert db.get(RiskModel, project) is None
            assert db.get(RiskSample, (task_id, due)) is None
            assert db.get(CalendarEvent, (uid, task_id)).external_id == "calendar-test"


def test_demo_sessions_and_board_order():
    async def scenario():
        from app import application

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=application), base_url="http://plant.test"
        ) as client:
            assert (
                await client.post(
                    "/api/auth/demo", json={}, headers={"origin": "https://elsewhere.example"}
                )
            ).status_code == 403
            assert (await client.post("/api/auth/demo", json={})).status_code == 200
            first = (await client.get("/api/workspace")).json()
            a, b = [t for t in first["tasks"] if t["status"] == "planned"]
            assert (
                await client.post(
                    f"/api/tasks/{b['id']}/move",
                    json={"status": "planned", "version": 1, "before_id": a["id"]},
                )
            ).status_code == 200
            state = (await client.get("/api/workspace")).json()
            assert [t["id"] for t in state["tasks"] if t["status"] == "planned"] == [
                b["id"],
                a["id"],
            ]
            await client.post("/api/auth/demo", json={})
            assert (await client.get(f"/api/tasks/{a['id']}/activity")).status_code == 404

    asyncio.run(scenario())
