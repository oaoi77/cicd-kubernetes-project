# CI/CD Kubernetes Project

A Flask to-do list application that is tested, containerized, scanned, published to
GitHub Container Registry and deployed to a local Kubernetes cluster by a GitHub Actions
CI/CD pipeline.

**Current version:** `v1.2.0` (see [Releases](#5-releases))

## Prerequisites
- [Docker Desktop](https://www.docker.com/products/docker-desktop/) with Kubernetes enabled
  (Settings → Kubernetes → Enable Kubernetes → Apply & restart)
- Python 3.12
- Git (on Windows, run the commands in WSL2 Ubuntu)

Get the code:
```bash
git clone https://github.com/oaoi77/cicd-kubernetes-project.git
cd cicd-kubernetes-project
```

## Git workflow
- `main`: release branch. Every push runs the full pipeline and deploys to Kubernetes.
- `develop`: integration branch (default branch). Protected: changes come in through pull
  requests and the `test` and `build-and-scan` checks must pass before merging.
- `feature/*`: new features, merged into `develop` via pull request
- `fix/*`: bug fixes, merged into `develop` via pull request
- `release/*`: prepares a release (bumps `VERSION`), merged into `main` via pull request



## 1. Application
A simple Flask to-do list application: each task has a title, created date, deadline,
an optional note and a priority (`low`, `medium`, `high`), and is shown as
**In progress**, **Overdue** (deadline passed) or **Completed**.
The web UI also supports editing tasks and a calendar view of deadlines.

### Endpoints
| Method | Path | Description |
|---|---|---|
| GET | `/` | Web UI |
| GET | `/health` | Health check (used by Docker and Kubernetes probes) |
| GET | `/version` | App version (from `APP_VERSION`) |
| GET | `/tasks` | List tasks (optional `?status=in_progress\|overdue\|done`) |
| POST | `/tasks` | Create task `{"title": "...", "deadline": "YYYY-MM-DD", "note": "...", "priority": "medium"}` |
| PATCH | `/tasks/<id>` | Edit task: any of `title`, `deadline`, `note`, `priority` |
| PUT | `/tasks/<id>` | Mark done / not done `{"done": true}` |
| DELETE | `/tasks/<id>` | Delete task |

Validation: `title` is required, `priority` must be `low`, `medium` or `high`, and
`deadline` must be empty or a real date in `YYYY-MM-DD` format. Invalid input returns
`400 Bad Request`; an unknown id returns `404 Not Found`.

### Run app locally
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m app.main
```
Open http://localhost:5000

### Run lint and tests
```bash
flake8 app tests
pytest -v
```
The test suite covers health check, create/list, validation errors, overdue status,
mark done, notes, editing, priority and deadline validation.

### Configuration
| Variable | Default | Description |
|---|---|---|
| `APP_VERSION` | `v1.0.0` | Version shown by `/version` (set at image build time) |
| `PORT` | `5000` | Port the app listens on |

## 2. Docker containerization
Image details:
- Base image: official `python:3.12-slim`, OS packages upgraded to fix known vulnerabilities
- Runs as a non-root user (`appuser`)
- Served by `gunicorn` on port `5000`
- `HEALTHCHECK` calls `/health` every 30s
- Version passed in with `--build-arg APP_VERSION=...`
- `.dockerignore` keeps tests, Git data, k8s manifests and local files out of the image

### Build and run app with Docker
```bash
docker build --build-arg APP_VERSION=v1.2.0 -t todo-app:v1.2.0 .
docker run -d -p 5000:5000 --name todo todo-app:v1.2.0
```

To verify that the app is running and shows status healthy:
```bash
docker ps
# STATUS should show (healthy) after ~30s
curl http://localhost:5000/version
```

Or pull the published image from GitHub Container Registry:
```bash
docker pull ghcr.io/oaoi77/todo-app:v1.2.0
docker run -d -p 5000:5000 --name todo ghcr.io/oaoi77/todo-app:v1.2.0
```

Stop and remove:
```bash
docker stop todo && docker rm todo
```

## 3. Deploy to Kubernetes
Kubernetes manifests in `k8s/`, running on the Docker Desktop Kubernetes cluster:
| File | Resource |
|---|---|
| `namespace.yaml` | Namespace `todo` |
| `configmap.yaml` | ConfigMap `todo-config` (`PORT`, `APP_ENV`) |
| `secret.yaml` | Secret `todo-secret` (`SECRET_KEY`, demo value only) |
| `deployment.yaml` | Deployment `todo-app`: 2 replicas, readiness and liveness probes on `/health`, CPU/memory requests and limits, RollingUpdate (`maxSurge: 1`, `maxUnavailable: 0`) |
| `service.yaml` | NodePort Service `todo-service` on port `30080` |

Deployment normally happens automatically from the pipeline. To apply manually:
```bash
kubectl config use-context docker-desktop
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/
kubectl get all -n todo
kubectl rollout status deployment/todo-app -n todo
```

Note: k8s/deployment.yaml in Git keeps the initial image tag (v1.0.0).
The pipeline sets the real version from the VERSION file at deploy time.
To deploy the current version manually, run this before kubectl apply:
sed -i "s|image: .*todo-app:.*|image: ghcr.io/oaoi77/todo-app:$(cat VERSION)|" k8s/deployment.yaml

To access the web app, open: http://localhost:30080

Manual rollback:
```bash
kubectl rollout history deployment/todo-app -n todo
kubectl rollout undo deployment/todo-app -n todo
```

## 4. CI/CD pipeline (GitHub Actions)
Defined in `.github/workflows/ci.yml`. It runs on every push and pull request to
`develop` and `main`. Each job only runs if the previous one succeeded.

| Job | Runs on | When | What it does |
|---|---|---|---|
| `test` | `ubuntu-latest` | always | Checkout, install dependencies, lint with `flake8`, run `pytest` |
| `build-and-scan` | `ubuntu-latest` | always | Build the Docker image, scan it with **Trivy**; fails on fixable `HIGH`/`CRITICAL` vulnerabilities |
| `publish` | `ubuntu-latest` | push to `main` only | Push image to GHCR with tags `<VERSION>`, `sha-<commit>`, `latest` |
| `deploy` | `self-hosted` (WSL) | push to `main` only | Deploy the new image to Kubernetes and verify it |

```
test ──> build-and-scan ──> publish ──> deploy
                            (main only)  (main only)
```


### Deploy job
The `deploy` job runs on a **self-hosted runner** on the developer machine (WSL2 Ubuntu),
because GitHub-hosted runners cannot reach the local Docker Desktop cluster.
1. Set the image in `k8s/deployment.yaml` to `ghcr.io/oaoi77/todo-app:<VERSION>`
2. `kubectl apply` the manifests (context `docker-desktop`)
3. Wait for `kubectl rollout status` (timeout 120s)
4. Smoke test: `curl` `/health` and check `/version` returns the new version
5. On failure: `kubectl rollout undo` to roll back to the previous version

Set up the self-hosted runner (one time):
1. On GitHub, open the repository **Settings → Actions → Runners → New self-hosted runner**
2. Choose **Linux** / **x64**
3. In WSL, run the **Download** and **Configure** commands shown on that page
   (create `~/actions-runner`, download and extract the runner, then `./config.sh --url ... --token ...`;
   press Enter to accept the default name and labels)
4. Make sure `kubectl` in WSL can reach the Docker Desktop cluster: `kubectl get nodes`

Start the runner (it must be running when you push to `main`):
```bash
cd ~/actions-runner
./run.sh
```
The runner then shows as **Idle** under Settings → Actions → Runners.

## 5. Releases

| Version | Changes |
|---|---|
| `v1.0.0` | First release: to-do app, Docker image, CI pipeline, Kubernetes deployment |
| `v1.1.0` | New features: edit tasks, priority levels, calendar view |
| `v1.2.0` | Bug fix (issue #17): invalid deadline formats are now rejected with `400` |

After each release, http://localhost:30080/version shows the new version.

## 6. Evidence
Screenshots, logs and links to successful and failed workflow runs are in
[`docs/evidence/`](docs/evidence/).