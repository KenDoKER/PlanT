from datetime import date
from types import SimpleNamespace

import httpx


def test_google_event_replay_and_removal():
    from modules.calendar_sync import send_event

    task = SimpleNamespace(
        id=42, title="Календарь", due=date(2028, 2, 29), status="active", assignee_id=2
    )
    event = SimpleNamespace(external_id="aaa222", fingerprint="", user_id=2)
    calls = []

    def respond(request):
        calls.append(request)
        return httpx.Response({"POST": 409, "PATCH": 200, "DELETE": 410}[request.method])

    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        event.fingerprint = send_event(client, event, task)
        assert [r.method for r in calls] == ["POST", "PATCH"]
        import json

        assert json.loads(calls[-1].content)["end"]["date"] == "2028-03-01"
        assert send_event(client, event, task) == event.fingerprint and len(calls) == 2
        task.status = "done"
        assert send_event(client, event, task) is None and calls[-1].method == "DELETE"
