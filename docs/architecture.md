# Miner Project Hub architecture

Miner Project Hub is a Python desktop application backed by a local development API and PostgreSQL. The desktop and API run as separate processes. Docker Compose runs the database, and Alembic manages its schema.

```mermaid
flowchart LR
    subgraph Host["Local host"]
        direction LR
        UI["PySide6 desktop"]
        HTTP["HTTPX API client"]
        API["Uvicorn / FastAPI"]
        ORM["SQLAlchemy sessions / psycopg"]
        MIG["Alembic CLI"]
        UI <--> HTTP
        HTTP <-->|"HTTP requests and JSON responses"| API
        API <--> ORM
    end
    subgraph Docker["Docker Compose"]
        DB[("PostgreSQL 17")]
        VOL[("postgres_data volume")]
        DB --- VOL
    end
    ORM <-->|"SQL over loopback"| DB
    MIG -->|"Schema migrations over loopback"| DB
```

## Desktop and API communication

The [desktop entry point](../desktop/main.py) starts the PySide6 application. The [main window](../desktop/app_window.py) owns the sidebar and selected project. My Projects lists and filters projects, opens a workspace, and submits the creation form. The workspace shows project metadata in Overview and provides project-scoped Tasks and Team tabs.

Widgets call the [HTTPX API client](../desktop/services/api_client.py) synchronously. It reads `API_BASE_URL` from the environment or repository `.env` and defaults to `http://127.0.0.1:8000`. The client sends JSON for create and update requests, checks HTTP status codes, and decodes JSON responses. The desktop reaches the database through the API. It uses explicit requests and refreshes after writes. When a task list fails to load during a project switch, the Tasks tab clears the previous rows and offers a retry for the current project.

[FastAPI](../server/main.py) registers routers for projects, tasks, users, project memberships, and authentication. [Pydantic schemas](../server/schemas.py) validate request bodies and shape responses. Database-backed handlers receive a [SQLAlchemy session](../server/database.py) per request, query or commit changes using the psycopg driver, and return the result to the desktop. `GET /health` checks API liveness independently of PostgreSQL. `GET /health/db` runs `SELECT 1` to check database connectivity.

## Current API routes

| Method | Path | Behavior |
| --- | --- | --- |
| GET | `/health` | Returns API liveness. |
| GET | `/health/db` | Returns database connectivity status. Returns 503 on a SQLAlchemy connection or query error. |
| GET | `/projects` | Lists projects visible to the authenticated user, newest ID first. |
| POST | `/projects` | Creates a project from its name, description, deadline, and team name. Returns 201. Description defaults to an empty string. Deadline and team name are optional. |
| PATCH / DELETE | `/projects/{project_id}` | Owner or teaching professor edits metadata or deletes the project after shared files are removed. |
| POST | `/classes/join` | Enrolls the authenticated student using a code. |
| DELETE | `/classes/{class_id}/enrollment` | Removes the authenticated student's enrollment. |
| GET | `/projects/{project_id}/tasks` | Lists tasks for the project. |
| POST | `/projects/{project_id}/tasks` | Creates a task from its title with an optional status (defaults to `To Do`), due date, and student assignee. Returns 201. |
| PATCH | `/projects/{project_id}/tasks/{task_id}` | Updates any of the title, `status` (`To Do`, `In Progress`, `Completed`), due date, or assignee. `is_complete` is still accepted and kept in step with `status`. The task must belong to the project in the path. |
| GET | `/users` | Lists the authenticated directory, including email and account role. |
| POST | `/users` | Allows professors to create a passwordless development Student. Returns 201, or 409 for a duplicate normalized email. |
| GET | `/projects/{project_id}/members` | Lists memberships joined to user details. |
| POST | `/projects/{project_id}/members` | Allows owners and teaching professors to add an existing user with a project role. Returns 201, or 409 for a duplicate membership. |
| DELETE | `/projects/{project_id}/members/{membership_id}` | Allows owners and teaching professors to remove a non-owner membership and returns 204. The user record remains. |
| POST | `/auth/register` | Creates a Student with password credentials. Returns 201 or 409 for an existing email. |
| POST | `/auth/login` | Returns an expiring bearer token for valid credentials. Returns 401 for invalid credentials. |
| GET | `/auth/me` | Returns the user for a valid bearer token. Returns 401 for a missing, invalid, revoked, or expired token. |
| POST | `/auth/logout` | Revokes the current bearer session and returns 204. Requires a valid token. |

FastAPI returns 422 for request validation errors. Project-scoped handlers return 404 when a required record is missing or a task or membership ID belongs to another project. These checks enforce resource consistency. Caller permissions are still planned. FastAPI generates `/docs`, `/redoc`, and `/openapi.json`.

## PostgreSQL models

[SQLAlchemy models](../server/models.py) define the following tables. Project, task, user, and membership tables have integer primary keys named `id`. Authentication sessions use the token digest as the primary key.

| Model / table | Fields and constraints |
| --- | --- |
| `Project` / `projects` | Required `name` (120 characters) and `description` (500). Optional `deadline` (date) and `team_name` (120). `created_at` is a timezone-aware timestamp defaulted by PostgreSQL. |
| `Task` / `tasks` | Indexed `project_id` foreign key, required `title` (200), optional `due_date` and `assignee_id`, `status` (`To Do`, `In Progress`, or `Completed`, defaults to `To Do`), `is_complete` (true only when completed), and `assigned_at` / `completed_at` timestamps recorded by the server. Deleting a project cascades to its tasks. |
| `User` / `users` | Required `name` (120), unique `email` (255), and `account_role` (20). Public creation assigns `Student`. Trusted provisioning can assign `Professor`. A nullable `password_hash` stores the Argon2id hash when credentials are established. |
| `ProjectMembership` / `project_memberships` | `project_id` and `user_id` foreign keys with a unique constraint on the pair. The API accepts `Member`, `Team Lead`, or `Reviewer` for `project_role` (30). Deleting either parent cascades to its memberships. |
| `AuthSession` / `auth_sessions` | SHA-256 `token_digest` (64 characters), indexed `user_id` foreign key, and timezone-aware `expires_at`. Deleting a user cascades to the user's sessions. |

Memberships link users and projects in a many-to-many relationship. A project's `team_name` is optional display metadata; memberships track the actual roster.

## Local Docker setup and migrations

[Docker Compose](../compose.yaml) runs `postgres:17-alpine`, checks readiness with `pg_isready`, and stores data in the named `postgres_data` volume. PostgreSQL listens on port 5432 in the container. Compose publishes it only on host loopback, using `POSTGRES_PORT` or 5432 by default. The API and Alembic read the `POSTGRES_*` settings from the environment or repository `.env`. The desktop uses only the API address.

Run `docker compose up -d db`, then `python -m alembic upgrade head` before starting the API. See the [local setup instructions](../README.md#run-locally-macos-linux-or-windows). [Alembic](../alembic/env.py) uses the server's connection settings and SQLAlchemy metadata. The current [revision chain](../alembic/versions) is:

| Revision | Schema change |
| --- | --- |
| `0001` | Creates projects. |
| `7668de201b35` | Adds project tasks. |
| `c4d8bdf07474` | Adds users and project memberships. |
| `b7e3a91c42d0` | Adds nullable project deadline and team name, preserving existing projects. |
| `6c7ab719eb23` | Adds nullable user password hashes and creates authentication sessions. |

[GitHub Actions](../.github/workflows/tests.yml) runs API and Qt checks and enables the PostgreSQL integration suite. The integration tests start a disposable PostgreSQL 17 container, apply the migrations, check for schema drift, and exercise the API and database constraints. The development database is outside that test setup.

## Implemented and planned functionality

| Area | Implemented | Planned |
| --- | --- | --- |
| Projects and tasks | Global project listing and creation, saved project metadata, project-scoped task listing and creation, and task completion. The API also supports reopening tasks. | Personal and class project workflows, ownership, and additional editing and deletion actions. |
| Users and teams | Development user records and project membership listing, addition, and removal. | Student invitations and professor-managed class rosters. |
| Authentication | Student registration, email/password login, current user, and logout. Trusted operators can provision Professor accounts and activate passwordless records. | PySide6 login and session handling. |
| Authorization | Project visibility uses explicit membership or teaching authority. Class codes are visible only to the teaching professor. | Project owners and teaching professors manage projects and memberships. |
| Files | Authorized users can upload, list, download, and remove persistent project files. | See storage and recovery below. |

Keep the current API in local development. Shared deployment requires HTTPS and access controls on business routes. See the [authentication guide](authentication.md) for provisioning and session details. PostgreSQL credentials belong on the server side.

## Desktop presentation

The desktop applies a shared Qt theme before sign-in. Pages and dialogs compose
standard widgets and reusable presentation from `desktop/ui/`. See the
[GUI design system guide](gui-design-system.md) for component usage, examples,
accessibility conventions, and packaging.


## Project file storage

PostgreSQL stores project ID, uploader ID, original name, UUID storage key,
byte count, type metadata, and an upload timestamp. Responses return the current
uploader name from the users table. The session supplies the uploader ID.
Project and uploader foreign keys restrict deletion while file records exist.
Project deletion returns 409 while shared files remain. Once they are removed,
project deletion cascades to tasks and memberships while preserving accounts
and class enrollments.

The backend writes bytes to `PROJECT_FILES_STORAGE_DIR`, defaulting to
`~/.miner-project-hub/project-files` for the backend account. Keep this directory
private to the service, outside source control, and outside any web server
document root. A future backend container can mount a persistent volume at
`/srv/project-files` and set `PROJECT_FILES_STORAGE_DIR=/srv/project-files`.
Back up the database and storage together during a maintenance window. Restore
both from the same backup.

The authenticated endpoints are scoped to `/projects/{project_id}/files`.
Use GET to list files, POST with the multipart field `file` to upload,
GET `/{file_id}/download` for an attachment, and DELETE `/{file_id}` to remove
a file. Existing project permissions govern listing, uploads, and downloads.
Uploaders may remove their own files. Project owners and professors teaching
the associated class may remove any file in that project. Ordinary membership
in another professor's project grants removal rights only for one's own uploads.

Filename validation rejects paths, control characters, and unusable names.
Files are stored with exclusive UUID names, so duplicate display names are
allowed. Downloads are binary attachments. Content type metadata is inferred
from the filename and does not establish file safety. The app does not scan,
execute, extract, or automatically open uploaded content.

The default 25 MiB limit applies to actual file bytes copied in bounded chunks.
The server authenticates before reading multipart data. The framework can spool
incoming parts to temporary disk before the file-size check finishes. The app
does not set a total storage quota. For a shared deployment, configure a request
body limit with room for multipart overhead, monitor storage usage, and use
approved malware scanning if required.

### Failure recovery

A file becomes visible only after its metadata commits. A failed upload removes
the newly written bytes when the database outcome is known. Deletion first moves
the file to a `.deleting` sibling while holding the metadata row lock. A failed
transaction restores the original path. After commit, the backend removes the
staged copy. If cleanup fails, the API returns an error and logs the pending key.
Process crashes and uncertain database commits can leave files for reconciliation.

To reconcile, stop file operations and back up both stores. Compare UUID filenames
with `SELECT storage_key FROM project_files`. For a `.deleting` file whose key
still has metadata, restore the original UUID filename if it is absent. With no
metadata row, the staged file can be moved to an operator quarantine for review.
A UUID file with no row may be an interrupted upload. Quarantine it after
confirming no request is in flight. If metadata exists but neither filename does,
recover the bytes from a matching backup. Review discrepancies before removing
anything permanently. Alembic downgrade removes metadata, so back up both stores
before downgrading.


## Collaboration and enrollment

Authorized project collaborators can create and update tasks. The API checks the
project and task association, validates assignees as student members, and
serializes task writes with membership changes. Team Lead continues to be a
project role and does not confer membership or project management authority.
Removing a member clears their task assignments in that project.

Enrollment codes are generated by PostgreSQL and available to the teaching
professor. Student class and project responses omit the code. Leaving a class
removes only the student's roster row. Explicit project membership, ownership,
tasks, and files remain. Alembic head `c18220ef3ae1` joins the enrollment and
file branches while retaining all earlier revisions.
