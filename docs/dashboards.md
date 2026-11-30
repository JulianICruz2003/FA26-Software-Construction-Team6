# Desktop dashboards

The desktop app uses the account role from `/auth/me` to choose a dashboard.
The API derives enrollment and project access from the bearer session.

## Student workflow

- **Dashboard** refreshes when opened and shows enrolled class and personal
  project totals with up to three previews each. Select a project preview to
  open its workspace, or use the quick actions to open the full lists.
- **My Classes** lists enrolled courses, CRNs, semesters, and personal projects
  associated with each course. Join Class uses the CRN and semester. Successful
  enrollment refreshes the class table.
- **My Projects** lists projects the student created or joined as a member.
  Search matches project and course information. The class filter includes
  standalone projects and classes represented in the visible project list.
  New Project uses the existing dialog and refreshes the list after creation.
  Double-click a project or select it and press Enter to open the workspace.
- **Project Workspace** retains its Overview, Tasks, Files, and Team tabs.
  Files are local selections. My Tasks opens the Tasks tab for the selected
  project or opens My Projects to choose one.

The professor dashboard keeps its existing navigation. Professors can list
their classes, view their rosters, create class projects, and open projects from
classes they teach via Browse Projects in Project Workspace.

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
behavior for authorized users, with removal of the creator membership blocked.

Existing project memberships continue to grant access. Projects without
memberships remain in the database. A professor who teaches the associated
class can still access a class project and add its team members. A standalone
project without memberships is absent from the browser until an administrator
can verify its membership and restore access. No historical ownership was
inferred or assigned. The schema and Alembic revision chain are unchanged.

## Manual acceptance

1. Sign in as a professor and create a class. Check that its roster is empty.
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
