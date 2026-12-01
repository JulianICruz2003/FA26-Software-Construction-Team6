# Miner Project Hub

**Python desktop project-management application for students and professors.**

Miner Project Hub is designed as **installable desktop software**, not a website. The PySide6 desktop application talks to a FastAPI backend backed by PostgreSQL. Projects, tasks, user records, and project memberships can already be saved in the development database. Shared deployment across computers is a future goal.

> **Current status (November 2026): Local development prototype.** The desktop app has Projects, Tasks, Team, Overview, and Files interfaces. Project listing/creation, task listing/creation/completion, user record creation/listing, and project membership listing/creation/removal are connected to FastAPI and PostgreSQL. **Project Files supports authenticated uploads, downloads, and removal of shared files.** The desktop app supports Student registration and sign-in to Student and Professor dashboards. Project authorization and course and review workflows are planned. Keep this prototype local and use development data.



## Tech stack

| Component | Technology | Purpose |
| --- | --- | --- |
| Desktop client | Python 3.12, PySide6 (Qt) | Desktop GUI for Windows/macOS/Linux |
| API client | HTTPX | Communicate with the server |
| Backend | FastAPI | API endpoints, authentication, and business rules |
| Database | PostgreSQL 17 | Shared relational data |
| ORM and migrations | SQLAlchemy 2, Alembic | Models and schema changes |
| Database development | Docker Compose | Reproducible local PostgreSQL |
| Tests | pytest, FastAPI TestClient | Automated checks |
| Packaging | PyInstaller | Build an application for each target OS |
| Collaboration | Git + GitHub | Branches, pull requests, code review |

## Architecture

The PySide6 desktop calls FastAPI over HTTP. The API uses SQLAlchemy and psycopg to reach PostgreSQL, which runs in Docker Compose for local development. Alembic manages the database schema. See the [architecture guide](docs/architecture.md) for the diagram, API routes, database models, and planned access controls.

## Prerequisites

Install these before following the setup:

1. **Python 3.12**: https://www.python.org/downloads/ (on Windows, check *Add Python to PATH* or use the `py` launcher)
2. **Git**: https://git-scm.com/
3. **Docker Desktop**: https://www.docker.com/products/docker-desktop/ (start Docker Desktop before starting the database)
4. **VS Code** (recommended): https://code.visualstudio.com/ and the Microsoft Python extension

Qt Designer is installed with PySide6. You do **not** need a separate Qt installation for this starter.

## Get the source code

Clone the team repository, then enter the project directory:

```bash
git clone https://github.com/JulianICruz2003/FA26-Software-Construction-Team6.git
cd FA26-Software-Construction-Team6
```

If you already have a working local checkout, use that directory instead of cloning a second copy. All the commands below are run from the repository root (the directory containing `compose.yaml`, `desktop/`, and `server/`).

## First-time setup — macOS / Linux

Run these commands **from the repository root** in Terminal:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements/dev.txt
cp .env.example .env
```

If `python3.12` is not found, check your Python installation and use a verified Python 3.12 executable. Never commit `.env`.

### macOS: workaround for a Qt Cocoa plugin error

If the app fails with **`Could not find the Qt platform plugin "cocoa"`**, you may be using a virtual environment whose Qt plugin files cannot be discovered. On one development Mac, `libqcocoa.dylib` existed in the `.venv` directory but was repeatedly marked `hidden`; changing the flag did not persist. A separate virtual environment outside the Desktop directory was used as a workaround. This issue is not necessarily caused by iCloud or Conda, and it does not require edits to the application source code.

From the repository root, create a fresh environment **outside the project/Desktop**:

```bash
# If another virtual environment is active:
deactivate
# If Conda (base) is active, also run: conda deactivate

mkdir -p "$HOME/.venvs"
python3.12 -m venv "$HOME/.venvs/miner-project-hub"
source "$HOME/.venvs/miner-project-hub/bin/activate"
python -m pip install --upgrade pip
python -m pip install -r requirements/dev.txt
```

If you have not created the configuration file yet:

```bash
cp .env.example .env
```

Test Qt *before* starting the desktop app:

```bash
python -c 'from PySide6.QtWidgets import QApplication; app = QApplication([]); print("Qt works!")'
```

If this prints `Qt works!`, launch the application after starting Docker and FastAPI (see **Run locally**):

```bash
python -m desktop.main
```

For later terminal sessions, activate the external environment with:

```bash
source "$HOME/.venvs/miner-project-hub/bin/activate"
```

If VS Code continues to activate the old `.venv`, use **Command Palette → Python: Select Interpreter → Enter interpreter path**, then select `~/.venvs/miner-project-hub/bin/python`. You can also bypass activation for a one-off launch:

```bash
"$HOME/.venvs/miner-project-hub/bin/python" -m desktop.main
```

Do **not** commit either environment to Git; the external `~/.venvs` folder is outside this repository, and the local `.venv/` directory is ignored.

## First-time setup — Windows (PowerShell)

Run these commands **from the repository root**:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements/dev.txt
Copy-Item .env.example .env
```

If PowerShell blocks activation, use Command Prompt with `.venv\Scripts\activate.bat`, or use `.\.venv\Scripts\python.exe` directly without activating. Avoid changing machine-wide execution policies solely for this project.

## Run locally (macOS, Linux, or Windows)

Use **three terminal sessions** with the repository root as the working directory. Ensure the virtual environment is active in the terminals running Python. On macOS, activate the environment you chose during setup; if you used the Cocoa workaround, use `source "$HOME/.venvs/miner-project-hub/bin/activate"` rather than `source .venv/bin/activate`.

**Before starting:** Open **Docker Desktop** and confirm that its engine is running. Docker's command-line tool can be installed even when the Docker daemon is stopped.

**Terminal 1 — Start PostgreSQL**

```bash
docker compose up -d db
docker compose ps
```

On first run (and after future schema changes), apply database migrations:

```bash
python -m alembic upgrade head
```

**Terminal 2 — Start the API server**

```bash
python -m uvicorn server.main:app --reload
```

The local API listens on `http://127.0.0.1:8000` by default. If port 8000 is already in use, find and stop the existing Uvicorn process instead of unknowingly running a second, outdated server. Try:

- API health: http://127.0.0.1:8000/health
- Database health: http://127.0.0.1:8000/health/db
- Interactive API docs (development only): http://127.0.0.1:8000/docs

**Local database port:** One development machine uses PostgreSQL on host port **5433** because `5432` was occupied. The starter `.env.example` and `compose.yaml` **default to 5432**; you can leave that default if it is free. If it is occupied, set `POSTGRES_PORT=5433` in your own `.env` (the Compose file uses that variable). Inside the container PostgreSQL still listens on 5432. Do not commit your personal `.env`.

**Terminal 3 — Launch desktop software**

```bash
python -m desktop.main
```

### Project file storage

The backend stores uploads in `~/.miner-project-hub/project-files` by default,
relative to the backend service user's home. Set `PROJECT_FILES_STORAGE_DIR`
in `.env` to an absolute path on a private, persistent filesystem if you need
a different location. `PROJECT_FILES_MAX_BYTES` defaults to `26214400`
(25 MiB per file). Apply migrations with `python -m alembic upgrade head` after
updating. Back up PostgreSQL and the upload directory together. See the
[storage and recovery notes](docs/architecture.md#project-file-storage) and
[macOS acceptance steps](docs/dashboards.md#project-files-acceptance-on-macos).

### Register and sign in

1. On the Sign In window, select **Create Account**.
2. Enter your full name and an email ending in `@miners.utep.edu` or `@utep.edu`. Email addresses are stored in lowercase.
3. Enter and confirm a password with 8–128 characters, at least one number, and at least one special character. Uppercase and lowercase letters are optional.
4. Select **Create Account** and acknowledge the success message. Sign in with the new account to open the Student Dashboard.

The desktop sends registration over HTTPX to FastAPI at `POST /auth/register`.
FastAPI validates credentials, assigns the Student role, and stores a salted
Argon2id password hash in PostgreSQL. Existing users can sign in with their
current credentials. A trusted server administrator provisions Professor accounts.
See the [authentication guide](docs/authentication.md) for provisioning and
session details.

To test locally, register with an unused university address in your development
database, sign in, and use **Sign Out**. Try creating the same account again
to confirm that the duplicate is rejected. Email ownership verification and
project authorization are still pending.

### Try class enrollment

Apply the latest Alembic migration before starting the API. It generates
enrollment codes for existing classes and preserves existing enrollments.

1. Sign in as a provisioned Professor. Create a class, go to **My Classes**,
   then select the class and copy its **Enrollment code**.
2. Open a second desktop client and sign in as a Student. Choose **My Classes**
   → **Join Class**. Try a malformed code, then paste the professor's code and
   verify the class appears. Try the same code again to verify the duplicate
   enrollment message.
3. On the professor's client, keep the class selected. The roster updates
   within about five seconds and shows the student's name and email.
4. On the student's client, select the class and choose **Leave Class**. Cancel
   once and verify the class remains. Repeat and confirm the leave. Verify the
   class disappears from **My Classes** and the student disappears from the
   professor's roster. Use the same code again to verify that rejoining works.

### Features currently available in local development

| Feature | Current behavior |
| --- | --- |
| Projects | List and create projects saved in PostgreSQL; double-click to open a workspace |
| Tasks | List, create, and mark tasks complete for the selected project; saved in PostgreSQL |
| Team | List, add, and remove project memberships; create passwordless development Student records; saved in PostgreSQL |
| Files | Upload, list, download, and remove shared files in authorized projects |
| Overview | Shows the project description, deadline, and team name. Status and summary counts remain placeholders |
| Class enrollment | Professors share enrollment codes and view their class rosters. Students join by code and can leave their classes |
| Diagrams, Activity, Reviews | Planned or placeholder features |
| Accounts | Desktop Student registration, sign-in and sign-out, and [Student and Professor dashboards](docs/dashboards.md) |

### Current development API routes

| Method | Route | Purpose |
| --- | --- | --- |
| GET / POST | `/classes` | List enrolled or taught classes, or create a class as a professor |
| POST | `/classes/join` | Join a class as a student with its enrollment code |
| GET | `/classes/{class_id}/roster` | View the roster as the professor teaching the class |
| DELETE | `/classes/{class_id}/enrollment` | Leave a class as the signed-in student |
| GET / POST | `/projects` | List or create projects |
| GET / POST | `/projects/{project_id}/tasks` | List or create tasks for a project |
| PATCH | `/projects/{project_id}/tasks/{task_id}` | Update task completion |
| GET / POST | `/users` | List users or create a passwordless development Student record with a university email |
| GET / POST | `/projects/{project_id}/members` | List or add project members |
| DELETE | `/projects/{project_id}/members/{membership_id}` | Remove project membership |
| GET | `/health`, `/health/db` | Check API and database connectivity |
| POST | `/auth/register` | Register a Student with an email and password |
| POST | `/auth/login` | Exchange credentials for an expiring bearer token |
| GET | `/auth/me` | Return the bearer token's user |
| POST | `/auth/logout` | Revoke the bearer session |

The class routes, `/auth/me`, and `/auth/logout` require a bearer token.
Only the professor teaching a class receives its enrollment code from the API.
Keep the API on loopback. See the [authentication guide](docs/authentication.md)
for migration and account provisioning.

**Stop development services**

Press `Ctrl+C` in the API terminal, close the desktop app, then stop the database:

```bash
docker compose down
```

This keeps your database volume. **Do not run `docker compose down -v` unless you intend to delete local database data.**

## Qt Designer (drag-and-drop GUI design)

With your Python environment active, run:

```bash
pyside6-designer
```

Designer saves `.ui` files. You can generate Python from a `.ui` file using `pyside6-uic`, or load the UI at runtime. Much of the existing desktop UI is currently built directly in Python. If Qt cannot find Cocoa on macOS, follow the **macOS Qt workaround** above rather than repeatedly running `chflags` without checking whether it changes the plugin flag.

## Running tests

```bash
python -m pytest -q
```

The default suite runs without PostgreSQL. To include the PostgreSQL integration
tests, start Docker and run:

```bash
RUN_POSTGRES_TESTS=1 python -m pytest -q
```

The integration suite starts its own PostgreSQL 17 container on a dynamically
assigned loopback port, applies Alembic migrations, and removes the container
after the run. It uses a temporary data volume and does not use the development
database or its credentials. GitHub Actions enables the integration suite.

## GUI design system

See the [GUI design system guide](docs/gui-design-system.md) for shared components, layout conventions, and contributor examples. Run `python -m examples.component_gallery` for the backend-free gallery, or `python -m examples.example_page` for a minimal runnable page.

## Building installable desktop software

Run on the operating system **you want to distribute for**:

```bash
python -m PyInstaller --name MinerProjectHub --windowed --onedir --add-data "desktop/ui/styles.qss:desktop/ui" desktop/main.py
```

The output goes to `dist/`. Windows builds must be produced on Windows; macOS builds on macOS. Distributing an executable does **not** deploy the server, and production clients must be configured with a reachable HTTPS API endpoint. Code signing/notarization may be required for smooth installation on users' systems.

## Connecting multiple computers (future deployment)

The `API_BASE_URL` setting in `.env` determines where the desktop app sends requests. `http://127.0.0.1:8000` works only when the server runs on the same computer. For multiple students/professors, deploy the FastAPI server to a trusted host with an HTTPS domain and configure each desktop app to use that URL. Do not expose local PostgreSQL to the internet or simply publish an unauthenticated development server.

Before shared deployment, require authentication and authorization on business routes, restrict cross-project access, use HTTPS, and add login throttling, secure file storage, backup and recovery, and monitoring. If using student records, coordinate with university policies and relevant privacy requirements.

## Environment variables

Copy `.env.example` into `.env`. Keep `.env` private and out of Git.

| Variable | Meaning |
| --- | --- |
| `POSTGRES_USER` | Development PostgreSQL user |
| `POSTGRES_PASSWORD` | Development PostgreSQL password (change sample value) |
| `POSTGRES_DB` | Database name |
| `POSTGRES_HOST` | Database hostname as seen by local API (`127.0.0.1` for this starter) |
| `POSTGRES_PORT` | Host-side PostgreSQL port (`5432` by default; use `5433` if `5432` is occupied) |
| `API_BASE_URL` | API URL used by the desktop app |

**Note:** After a Docker PostgreSQL volume has already been initialized, changing the password in `.env` alone won't change the database user's existing password. Reset it explicitly or recreate a disposable development volume if you can afford to lose its data.

## Repository layout

```text
miner-project-hub/
├── .env.example                 # Example configuration (do not commit .env)
├── .gitignore
├── alembic/                     # Database migrations (projects, tasks, users, memberships)
│   ├── env.py
│   └── versions/
├── alembic.ini
├── compose.yaml                 # PostgreSQL development container
├── desktop/
│   ├── main.py                  # Desktop entry point
│   ├── app_window.py            # Main window and sidebar navigation
│   ├── services/api_client.py   # HTTPX calls to FastAPI
│   ├── dialogs/                 # Create-project dialog
│   └── pages/
│       ├── projects.py          # Project list
│       ├── project_workspace.py # Workspace and tabs
│       └── workspace/           # Overview, Tasks, Files, Team
├── docs/
├── requirements/
│   ├── desktop.txt
│   ├── server.txt
│   └── dev.txt
├── server/
│   ├── database.py
│   ├── main.py                  # FastAPI app and router registrations
│   ├── models.py                # Projects, Tasks, Users, Memberships
│   ├── schemas.py               # Pydantic API schemas
│   └── routes/
│       ├── projects.py
│       ├── tasks.py
│       ├── teams.py
│       └── users.py
└── tests/
```

## Team workflow (GitHub)

1. Protect `main` if your repository settings allow it.
2. Create feature branches such as `feature/login-window`, `feature/projects-api`, and `feature/task-dashboard`.
3. Open a pull request for each coherent change; ask a teammate to review.
4. Run `python -m pytest -q` before merging.
5. Add or update Alembic migrations when changing database models. Avoid editing production schemas manually.
6. Do not commit `.env`, passwords, access tokens, actual student records, or large uploaded project files.

## Roadmap

- [x] Desktop window and local API health checks
- [x] PostgreSQL development configuration and Alembic migrations
- [x] Initial automated API smoke test
- [x] Project listing and creation backed by PostgreSQL
- [x] Task listing, creation, and completion backed by PostgreSQL
- [x] Development user records and project membership endpoints
- [x] Desktop Team Management integration
- [ ] Full Projects/Tasks CRUD (editing and deleting as appropriate)
- [x] Shared file upload, download, storage, and access control
- [x] Backend authentication, Student registration, and trusted account provisioning
- [x] Desktop Student registration, sign-in, and role-based dashboards
- [ ] Email ownership verification and role-based project permissions
- [ ] Courses, reviews, project assignments, diagrams, and activity history
- [ ] Multi-device synchronization and deployment
- [ ] Packaging, backup/restore, security review, and final documentation

## Troubleshooting

- **`python3.12` / `py -3.12` is missing:** Install Python 3.12 and restart your terminal.
- **Docker cannot connect to `~/.docker/run/docker.sock`:** Start Docker Desktop, wait until the engine is running, then retry `docker compose up -d db` and check `docker compose ps`.
- **Database is not ready:** Wait for `docker compose ps` to show healthy, inspect `docker compose logs db`, and run migrations again.
- **Port 5432 already used:** Set `POSTGRES_PORT=5433` in your local `.env`, then rerun `docker compose up -d db` (the provided Compose config reads that variable).
- **Cannot connect from another computer:** `127.0.0.1` always means *that computer*. A deployed API needs its own reachable address and HTTPS configuration.
- **Qt cannot find `cocoa`:** Check which Python is active (`which python` or `python -c "import sys; print(sys.executable)"`). On macOS, follow the external-virtual-environment workaround above. If it persists, diagnose using `QT_DEBUG_PLUGINS=1 python -m desktop.main`.
- **Projects do not load (`[Errno 61] Connection refused`):** Start FastAPI; confirm that `API_BASE_URL` in `.env` matches the running port, typically `http://127.0.0.1:8000`. Check `/health` and `/projects` in a browser.
- **Port 8000 already in use:** Another process may already be serving an old copy of the API. Check `lsof -nP -iTCP:8000 -sTCP:LISTEN` on macOS and stop the appropriate old server before starting a new one.
- **Users/Teams endpoints missing in Swagger:** Verify `server/main.py` imports and includes the routers, then restart the Uvicorn process serving the configured API port.
- **Add Existing Member finds no users:** Create a development user with **Create New Member** first; existing members are excluded from the dropdown.

## Useful official documentation

- Qt for Python: https://doc.qt.io/qtforpython-6/
- FastAPI: https://fastapi.tiangolo.com/
- SQLAlchemy: https://docs.sqlalchemy.org/en/20/
- Alembic: https://alembic.sqlalchemy.org/
- PostgreSQL: https://www.postgresql.org/docs/
- Docker Compose: https://docs.docker.com/compose/
- PyInstaller: https://pyinstaller.org/en/stable/

## License

No license has been selected by the project team yet. Before public distribution, choose an appropriate license and review Qt/PySide6 licensing obligations.
