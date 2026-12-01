# Desktop dashboards

The desktop app uses the account role from `/auth/me` to choose a dashboard.
The API derives enrollment and project access from the bearer session.

## Student workflow

- **Dashboard** refreshes when opened and shows enrolled class and personal
  project totals with up to three previews each. Select a project preview to
  open its workspace, or use the quick actions to open the full lists.
  Personal Task Progress counts assignments to your authenticated user ID
  across accessible projects. It shows status totals and previews upcoming
  and overdue tasks.
- **My Classes** lists enrolled courses, CRNs, semesters, and personal projects
  associated with each course. Join Class uses the code shared by the teaching
  professor. Use **Leave Class** to withdraw your own enrollment. The class
  list refreshes, and explicit project membership and ownership remain in place.
- **My Projects** lists projects the student created or joined as a member.
  Search matches project and course information. The class filter includes
  standalone projects and classes represented in the visible project list.
  New Project uses the existing dialog and refreshes the list after creation.
  Double-click a project or select it and press Enter to open the workspace.
- **My Tasks** lists your assignments, including completed tasks and tasks
  without a due date. Search task titles or project names and combine project,
  status, and deadline filters. The summary covers all your projects. Use a
  task's **Open Project Tasks** action to open its workspace.
- **Project Workspace** retains its Overview, Tasks, Files, and Team tabs.
  Files are shared through the authenticated project API. Make task edits in
  the existing Tasks tab. Owners and teaching professors can use **Edit Project**
  or **Delete Project** in the workspace. Remove any shared files before deletion.
  Return to the dashboard or My Tasks to refresh your progress.

## Professor workflow

- **Dashboard** refreshes on entry and has a manual refresh button. It shows
  totals and up to three previews each for classes taught and associated
  projects. Class previews include project counts. Project previews open the
  existing workspace. The task section shows status totals, overall completion,
  per-project progress previews, and upcoming and overdue task previews.
- **Reviews / Progress** monitors assigned and unassigned tasks in taught-class
  projects. Class and project filters scope the totals, per-project progress,
  and deadline lists. Project-level deadlines appear separately on project
  cards. Select a project or task action to open its workspace.
- **My Classes** lists taught courses with CRN, semester, and project count.
  Select a row to load its student roster and enable **View Selected Class
  Projects**. Use **View Details** to copy the course enrollment code and **Create Class** to add a course.
- **Class Projects** starts with **All classes** and includes a filter for every
  taught course, including courses with zero projects. Search matches project
  names, descriptions, teams, and course metadata. Double-click a card or press
  Enter on a selected card to open its workspace. Use **Refresh** after a load
  error or after another user creates a project.
- **Project Workspace → Browse Projects** shows all projects the professor can
  access, including standalone projects and projects shared via membership.
  Those projects count toward the Professor Dashboard only when associated
  with one of the professor's taught courses.

## Task progress and deadline rules

Progress divides completed tasks by total tasks and rounds to a whole
percentage using the same convention as the workspace. Across projects,
it divides the combined completed count by the combined task count. A project
with zero tasks displays an empty state. In Progress tasks count separately.

Deadlines use the desktop's local calendar. An incomplete task is overdue
before today, due today on today's date, upcoming through six days after
today, and later after that. The upcoming count includes due-today tasks.
Tasks without deadlines stay in My Tasks. Completed tasks and tasks without
deadlines stay out of upcoming and overdue counts. Upcoming and overdue
lists start with the earliest date and break ties by project and task ID.

Dashboards and task pages refresh on entry and on demand. Refresh uses
the authenticated class and project lists and requests tasks once per project
in scope. The task endpoints enforce project access. Student assignment and
professor teaching filters scope the dashboard within those authorized
results. The summary shows an error if any task request fails.

## API and historical data

`GET /classes` uses the existing session-scoped roster query for students and
the teaching assignment for professors. `GET /projects` returns projects with
an explicit membership for the signed-in user, plus projects in courses they
teach for professors. Project responses expose `class_id` and `course` (ID, name,
CRN, and semester), with both fields set to null for standalone projects.

`POST /projects` and `POST /classes/{class_id}/projects` save an Owner membership
for the creator in the same transaction as the project. Creating a class project
requires enrollment or teaching that class. Workspace task and team endpoints
require the same project access as the list. Team operations retain their existing
behavior for authorized users, with only owners and teaching professors allowed to change memberships. The creator membership cannot be removed.

Existing project memberships continue to grant access. Projects without
memberships remain in the database. A professor who teaches the associated
class can still access a class project and add its team members. A standalone
project without memberships is absent from the browser until an administrator
can verify its membership and restore access. No historical ownership was
inferred or assigned. The enrollment and file migration branches converge at Alembic head `c18220ef3ae1`.

## Manual acceptance

1. Sign in as a professor, create a class, and copy its enrollment code from View Details. Check that its roster is empty.
2. Sign in as a new student. Confirm both dashboard totals are zero. Join the
   class and confirm the course name, CRN, and semester appear immediately.
3. Create a standalone project and a project associated with that class. Check
   their metadata, search, and both filter options. Return to the dashboard and
   confirm it shows one class and two projects. Check the My Classes project column.
4. Open a project from the dashboard and another from My Projects. Check Overview,
   Tasks, Files, and Team. Create and complete a task and add another student in Team.
5. Sign in as the other student. Confirm that shared team membership makes the
   project visible. Enroll both students in the same class and verify that a
   separate project with no shared membership remains private. Sign in as the
   teaching professor and confirm the roster and class project are available.
6. Stop the API, revisit the lists and dashboard, and check the error states.
   Restart the API and use the refresh controls. Repeat navigation at the
   minimum window size and with display scaling enabled.

### Professor Dashboard acceptance

1. Sign in as a professor and create two classes. Return to the dashboard and
   verify their names, CRNs, semesters, zero project counts, and the class total.
2. Create a project associated with one of the classes and a standalone project.
   Confirm that only the associated project appears in the class project total,
   preview, and Class Projects page. Open the preview and check the workspace tabs.
3. In My Classes, select each course. Verify its roster and project count, then
   use **View Selected Class Projects**. Verify the empty state for the course
   without projects. Switch to **All classes** and search by project or team name.
4. With a second professor, create a project in a separate course. Verify that
   the first professor sees it in **Browse Projects** only after being added as
   an explicit member, and that it stays outside the first professor's class views.
5. Stop the API, refresh the dashboard and Class Projects, then restart the API
   and retry. Check the three professor pages at the smallest window size and
   with display scaling enabled.

### Class management acceptance

1. Select a taught class in My Classes. Open **View Details** and compare the
   class information and counts with the roster and project list.
2. Open **Edit Class** and check that the current name, CRN, term, and year
   are prefilled. Try a blank name or invalid CRN, then save a valid edit.
   Reopen the dashboard and verify the updated class. Sign in as an enrolled
   student and refresh My Classes to check that the enrollment is still present.
3. Select a class with projects and confirm deletion. Verify that the error
   leaves projects and enrolled students in place.
4. Select a class with no projects and cancel deletion once. Confirm on the
   second attempt and verify that the class and its roster are cleared. Repeat
   at the minimum window size and with display scaling enabled.

### Project Files acceptance on macOS

1. Activate the Python 3.12 environment and install the development requirements.
   Set a private persistent storage directory in `.env` if you want to override the default.
2. Run `docker compose up -d db`, `python -m alembic upgrade head`, and
   `python -m uvicorn server.main:app --reload`. In a second terminal, run
   `python -m desktop.main`.
3. Sign in as a student and upload multiple files in a project workspace. Check
   name, type, size, uploader, and local upload time. Switch projects and confirm
   that the lists stay separate.
4. Sign in as an authorized teammate and refresh. Download a file to a new local
   path and compare it to the original with `shasum -a 256`. Upload another file
   and confirm that it shows the teammate's name.
5. Restart the desktop app and backend and check that both files remain. Users
   on different computers must connect to the same backend and persistent
   storage using an approved deployment.
6. As an ordinary member, verify that you can remove your own uploads. Verify
   that the owner or the professor teaching the associated class can remove
   another user's upload. Cancel the dialog once before confirming.
7. Attempt an upload larger than the configured limit and confirm it is rejected.
   Repeat at the minimum window size or with increased display scaling.

Downloads require a local destination filesystem that supports hard links so the
complete temporary download can be published atomically without replacing an
existing file. If your destination does not support hard links, use another
local directory.

### Task progress acceptance on macOS

Set up the Python 3.12 virtual environment and `.env` using the README.
With Docker Desktop running, use the following commands from the repository:

```bash
docker compose up -d db
python -m alembic upgrade head
python -m uvicorn server.main:app --reload
```

Open a second terminal with the same environment and run `python -m desktop.main`.

1. Sign in as a student, join a class, and open an authorized project. Set up
   tasks assigned to you and to another student, including completed, in-progress,
   unassigned, overdue, due-today, and undated examples.
2. Return to the Student Dashboard and check the assignment counts and deadline
   previews. In My Tasks, combine project, status, and deadline filters with a
   search. Open a task's workspace, change it in Tasks, and return to check the
   refreshed summary.
3. Sign in as a professor with at least two taught-class projects. Compare the
   dashboard's overall completion with the count of all completed tasks divided
   by all tasks. In Reviews / Progress, filter by class and project, inspect
   upcoming and overdue tasks, and open a workspace.
4. Check that standalone projects and another professor's projects shared with
   you stay out of teaching progress. Check a project with zero tasks. Stop the
   API, refresh, then restart it and retry. Switch accounts and verify the new
   account's scope. Repeat at minimum window size and increased display scaling.


### Final demonstration checklist

1. On macOS, activate the Python 3.12 virtual environment, start PostgreSQL with
   `docker compose up -d db`, and run `python -m alembic upgrade head`.
   Start `python -m uvicorn server.main:app --reload` and run
   `python -m desktop.main` in another terminal.
2. Create a class as a professor and join using its code as a student.
   Check the professor's roster. Leave as the student and verify that the
   roster refreshes while explicit project membership stays available.
3. Create a class project, add a member as the owner, and exercise task
   assignments, deadlines, and status. Check both dashboards and progress views.
4. Upload as one member and download as another. Edit the project name and
   deadline, then verify the task and upload remain. Confirm that project
   deletion is blocked until all shared files are removed.
5. Remove files, delete as the owner or teaching professor, and verify that
   the class, students, and enrollments remain. Confirm an ordinary member
   cannot edit or delete the project or change its membership.
