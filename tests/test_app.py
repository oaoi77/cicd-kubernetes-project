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
