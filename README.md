# CI/CD Kubernetes Project
## Git workflow
- `main`: release branch
- `develop`: integration branch
- `feature/*`: new features, merged into `develop` via pull request

## 1. Application
A simple Flask to-do list application: each task has a title, created date, deadline and an optional note, and is shown as
**In progress**, **Overdue** (deadline passed) or **Completed**.

### Endpoint
| Method | Path | Description |
|---|---|---|
| GET | `/` | Web UI |
| GET | `/health` | Health check |
| GET | `/version` | App version (from `APP_VERSION`) |
| GET | `/tasks` | List tasks (optional `?status=in_progress\|overdue\|done`) |
| POST | `/tasks` | Create task `{"title": "...", "deadline": "YYYY-MM-DD", "note": "..."}` |
| PUT | `/tasks/<id>` | Mark done / not done `{"done": true}` |
| DELETE | `/tasks/<id>` | Delete task |

### Run app locally 
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m app.main
```
Open http://localhost:5000

### Run tests
```bash
pytest -v
```
## 2. Docker containerization

### Build and Run app with Docker
```bash
docker build -t todo-app:v1.0.0 .
docker run -d -p 5000:5000 --name todo todo-app:v1.0.0
```

To verify that the app is running and show status healthy
```
docker ps            
# STATUS should show (healthy) after ~30s
```

## Deploy to Kubernetes
Kubernetes manifests in `k8s/` including: Namespace, ConfigMap, Secret, Deployment with 2 replicas, probes, resouces and RollingUpdate, NodePort Service.

```bash
kubectl config use-context docker-desktop
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/
kubectl get all -n todo
```

To access to the web app, type the address:
http://localhost:30080 