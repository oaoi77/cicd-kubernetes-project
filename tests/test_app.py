# Automated tests for the To-Do API
from app.main import app


# Create a Flask test client (no real server needed)
def client():
    return app.test_client()


# /health should return status ok
def test_health():
    assert client().get("/health").json == {"status": "ok"}


# A created task should appear in the list as in_progress
def test_create_and_list_task():
    c = client()
    r = c.post("/tasks", json={"title": "Learn K8s", "deadline": "2999-01-01"})
    assert r.status_code == 201
    assert r.json["status"] == "in_progress"
    assert any(t["title"] == "Learn K8s" for t in c.get("/tasks").json)


# Creating a task without a title should return 400
def test_create_without_title():
    assert client().post("/tasks", json={}).status_code == 400


# A task with a past deadline should be overdue
def test_overdue_task():
    r = client().post("/tasks", json={"title": "Old", "deadline": "2000-01-01"})
    assert r.json["status"] == "overdue"


# Marking a task done should move it to "done"
def test_mark_done():
    c = client()
    task_id = c.post("/tasks", json={"title": "Finish"}).json["id"]
    assert c.put(f"/tasks/{task_id}", json={"done": True}).json["status"] == "done"
    done = c.get("/tasks?status=done").json
    assert any(t["id"] == task_id for t in done)


# A note should be saved with the task
def test_task_note():
    r = client().post("/tasks", json={"title": "Report", "note": "Write findings"})
    assert r.json["note"] == "Write findings"


# v1.1.0: edit a task's title, deadline and note
def test_edit_task():
    c = client()
    task = c.post("/tasks", json={"title": "Old title"}).json
    r = c.patch(f"/tasks/{task['id']}", json={
        "title": "New title", "deadline": "2099-01-01", "note": "updated"})
    assert r.status_code == 200
    assert r.json["title"] == "New title"
    assert r.json["deadline"] == "2099-01-01"
    assert r.json["note"] == "updated"


# v1.1.0: editing a missing task returns 404, empty title returns 400
def test_edit_task_errors():
    c = client()
    assert c.patch("/tasks/999", json={"title": "x"}).status_code == 404
    task = c.post("/tasks", json={"title": "A"}).json
    assert c.patch(f"/tasks/{task['id']}", json={"title": ""}).status_code == 400


# v1.1.0: priority defaults to medium, can be set and edited, invalid value rejected
def test_task_priority():
    c = client()
    assert c.post("/tasks", json={"title": "Default"}).json["priority"] == "medium"
    task = c.post("/tasks", json={"title": "Urgent", "priority": "high"}).json
    assert task["priority"] == "high"
    r = c.patch(f"/tasks/{task['id']}", json={"priority": "low"})
    assert r.json["priority"] == "low"
    assert c.post("/tasks", json={"title": "X", "priority": "urgent"}).status_code == 400


# v1.2.0 bug fix: invalid deadline formats are rejected on create and edit
def test_invalid_deadline_rejected():
    c = client()
    for bad in ["31/12/2026", "abc", "2026-13-01", "2026-2-3"]:
        assert c.post("/tasks", json={"title": "T", "deadline": bad}).status_code == 400
    task = c.post("/tasks", json={"title": "T", "deadline": "2099-12-31"}).json
    assert c.patch(f"/tasks/{task['id']}", json={"deadline": "12/31/2099"}).status_code == 400
    assert c.patch(f"/tasks/{task['id']}", json={"deadline": ""}).json["deadline"] is None
