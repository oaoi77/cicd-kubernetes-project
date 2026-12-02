# Simple To-Do / Task Manager built with Flask
import os
from datetime import date
from flask import Flask, jsonify, request, render_template

app = Flask(__name__)

# In-memory storage: {task_id: task_dict}. Data is lost on restart.
tasks = {}
next_id = 1

# Allowed priority levels (v1.1.0)
PRIORITIES = ("low", "medium", "high")


# v1.2.0 bug fix: accept only empty or a real YYYY-MM-DD date as deadline
def valid_deadline(value):
    if not value:
        return True
    try:
        return date.fromisoformat(value).isoformat() == value
    except (TypeError, ValueError):
        return False


# Add a computed "status": done, overdue, or in_progress
def with_status(task):
    t = dict(task)
    if t["done"]:
        t["status"] = "done"
    elif t["deadline"] and t["deadline"] < date.today().isoformat():
        t["status"] = "overdue"
    else:
        t["status"] = "in_progress"
    return t


# Web UI
@app.get("/")
def index():
    return render_template("index.html")


# Health check used by Docker and Kubernetes probes
@app.get("/health")
def health():
    return jsonify(status="ok")


# Return the app version, read from the APP_VERSION env variable
@app.get("/version")
def version():
    return jsonify(version=os.getenv("APP_VERSION", "v1.0.0"))


# List tasks. Optional filter: ?status=done|in_progress|overdue
@app.get("/tasks")
def list_tasks():
    result = [with_status(t) for t in tasks.values()]
    status = request.args.get("status")
    if status:
        result = [t for t in result if t["status"] == status]
    return jsonify(result)


# Create a task. Body: {"title": "...", "deadline": "YYYY-MM-DD", "note": "..."}
@app.post("/tasks")
def create_task():
    global next_id
    data = request.get_json(silent=True) or {}
    if not data.get("title"):
        return jsonify(error="title is required"), 400
    if not valid_deadline(data.get("deadline")):
        return jsonify(error="deadline must be a date in YYYY-MM-DD format"), 400
    priority = data.get("priority", "medium")
    if priority not in PRIORITIES:
        return jsonify(error="priority must be low, medium or high"), 400
    task = {
        "id": next_id,
        "title": data["title"],
        "created": date.today().isoformat(),
        "deadline": data.get("deadline") or None,
        "note": data.get("note", ""),
        "priority": priority,
        "done": False,
    }
    tasks[next_id] = task
    next_id += 1
    return jsonify(with_status(task)), 201


# Mark a task as done / not done. Body: {"done": true/false}
@app.put("/tasks/<int:task_id>")
def update_task(task_id):
    if task_id not in tasks:
        return jsonify(error="not found"), 404
    data = request.get_json(silent=True) or {}
    tasks[task_id]["done"] = bool(data.get("done", True))
    return jsonify(with_status(tasks[task_id]))


# Edit a task (v1.1.0). Body may contain any of: title, deadline, note, priority
@app.patch("/tasks/<int:task_id>")
def edit_task(task_id):
    if task_id not in tasks:
        return jsonify(error="not found"), 404
    data = request.get_json(silent=True) or {}
    if "title" in data and not data["title"]:
        return jsonify(error="title cannot be empty"), 400
    if "priority" in data and data["priority"] not in PRIORITIES:
        return jsonify(error="priority must be low, medium or high"), 400
    if "deadline" in data and not valid_deadline(data["deadline"]):
        return jsonify(error="deadline must be a date in YYYY-MM-DD format"), 400
    for field in ("title", "deadline", "note", "priority"):
        if field in data:
            tasks[task_id][field] = data[field] or (None if field == "deadline" else "")
    return jsonify(with_status(tasks[task_id]))


# Delete a task by id
@app.delete("/tasks/<int:task_id>")
def delete_task(task_id):
    if tasks.pop(task_id, None) is None:
        return jsonify(error="not found"), 404
    return "", 204


# Run the server; 0.0.0.0 makes it reachable inside a container
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 5000)))
