import asyncio
import json
import socket

import httpx
import pytest
from cryptography.fernet import Fernet


def test_project_assistant(monkeypatch):
    asyncio.run(assistant_workflow(monkeypatch))


async def assistant_workflow(monkeypatch):
    from app import application
    from modules import assistant

    replies = []
    api_key = "test-key-not-a-real-credential"
    monkeypatch.setenv("TOKEN_KEY", Fernet.generate_key().decode())

    def fake_provider(endpoint, key, model, messages, tools, **options):
        assert (endpoint, key, model) == ("https://provider.example/v1", api_key, "test-model")
        if messages[-1]["role"] == "tool":
            assert json.loads(messages[-1]["content"])[0]["title"] == "Авторизация"
        return replies.pop(0)

    def call(name, arguments):
        return {"tool_calls": [{"id": "test-call", "function": {
            "name": name, "arguments": json.dumps(arguments),
        }}]}

    def client():
        return httpx.AsyncClient(
            transport=httpx.ASGITransport(app=application), base_url="http://plant.test"
        )

    monkeypatch.setattr(assistant, "complete", fake_provider)
    async with client() as owner, client() as outsider:
        for actor, name in [(owner, "Лена"), (outsider, "Олег")]:
            response = await actor.post("/api/auth/register", json={
                "email": f"assistant-{name == 'Лена'}@example.org",
                "name": name, "password": "sample-password-123",
            })
            assert response.status_code == 200
        workspace = (await owner.get("/api/workspace")).json()
        project = workspace["projects"][0]["id"]
        assignee = workspace["me"]["id"]
        settings = "/api/assistant/settings"
        response = await owner.put(settings, json={
            "endpoint": "https://provider.example/v1/", "model": "test-model", "api_key": api_key,
        })
        assert response.status_code == 200
        assert api_key not in (await owner.get(settings)).text
        assert (await outsider.get(settings)).json()["configured"] is False
        assert (await owner.put(settings, json={
            "endpoint": "https://another.example/v1", "model": "test-model",
        })).status_code == 422
        replies.append(call("find_tasks", {"query": ""}))
        assert (await owner.post("/api/assistant/test", json={})).status_code == 200

        base = f"/api/projects/{project}/assistant"
        assert (await outsider.post(base + "/chat", json={"message": "Все задачи"})).status_code == 404
        replies.append(call("create_task", {"title": "Авторизация", "assignee_id": assignee}))
        response = await owner.post(base + "/chat", json={"message": "Создай задачу"})
        first = response.json()["proposal"]
        assert (await owner.get("/api/workspace")).json()["tasks"] == []
        apply = f"{base}/proposals/{first['id']}/apply"
        assert (await outsider.post(apply, json={})).status_code == 404
        task = (await owner.post(apply, json={})).json()["id"]
        assert (await owner.post(apply, json={})).json() == {"id": task}
        assert len((await owner.get("/api/workspace")).json()["tasks"]) == 1
        activity = (await owner.get(f"/api/tasks/{task}/activity")).json()
        assert activity[0]["body"].startswith("Через ИИ-ассистента")

        replies.extend([call("find_tasks", {"query": f"PL-{task}"}), {"content": "Найдена задача"}])
        assert (await owner.post(base + "/chat", json={"message": "Найди задачу"})).json() == {
            "message": "Найдена задача",
        }

        replies.append(call("change_task", {"task_id": task, "status": "active",
                                            "due": "2027-01-02", "assignee_id": None}))
        changed = (await owner.post(base + "/chat", json={"message": "Измени задачу"})).json()
        update = f"{base}/proposals/{changed['proposal']['id']}"
        assert (await owner.post(update + "/apply", json={})).status_code == 200
        saved = (await owner.get("/api/workspace")).json()["tasks"][0]
        assert (saved["status"], saved["due"], saved["assignee_id"]) == ("active", "2027-01-02", None)

        replies.append(call("change_task", {"task_id": task, "status": "done"}))
        stale = (await owner.post(base + "/chat", json={"message": "Закрой задачу"})).json()
        proposal = f"{base}/proposals/{stale['proposal']['id']}"
        move = await owner.post(f"/api/tasks/{task}/move", json={"status": "review", "version": saved["version"]})
        assert move.status_code == 200
        assert (await owner.post(proposal + "/apply", json={})).status_code == 409
        assert (await owner.post(proposal + "/discard", json={})).status_code == 200
        assert (await owner.post(proposal + "/apply", json={})).status_code == 404


def test_provider_requires_public_https(monkeypatch):
    from modules.assistant_provider import normalize_endpoint, public_address
    from plant_core.http import Problem

    assert normalize_endpoint("https://provider.example/v1/") == "https://provider.example/v1"
    for invalid in ("http://provider.example/v1", "https://user:pass@provider.example",
                    "https://provider.example/v1?key=example"):
        with pytest.raises(Problem):
            normalize_endpoint(invalid)
    monkeypatch.setattr(socket, "getaddrinfo", lambda *args, **kwargs: [
        (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 443)),
    ])
    with pytest.raises(Problem, match="публичному адресу"):
        public_address("provider.example")
