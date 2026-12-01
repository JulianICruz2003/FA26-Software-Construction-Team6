from datetime import date

from desktop.pages.projects import projects_for_classes
from desktop.task_progress import deadline_entries, load_task_entries, summarize


class SessionReads:
    def __init__(self, api, headers):
        self.api = api
        self.headers = headers

    def get(self, path):
        response = self.api.get(path, headers=self.headers)
        assert response.status_code == 200, response.text
        return response.json()

    def get_classes(self):
        return self.get("/classes")

    def get_projects(self):
        return self.get("/projects")

    def get_tasks(self, project_id):
        return self.get(f"/projects/{project_id}/tasks")


def test_persisted_progress_uses_authenticated_project_and_assignment_scopes(api, account_session):
    _, professor = account_session("Robin Rivers", "Professor")
    professor_b_id, professor_b = account_session("Casey Rivers", "Professor")
    student_id, student = account_session("Sam Rivers")
    partner_id, partner = account_session("Alex Rivers")

    def post(path, headers, **payload):
        response = api.post(path, headers=headers, json=payload)
        assert response.status_code == 201, response.text
        return response.json()

    def course(headers, crn):
        return post("/classes", headers, course_name=f"Course {crn}", crn=crn, semester="Fall 2026")

    first, second, other = course(professor, "01234"), course(professor, "01235"), course(professor_b, "01236")
    one = post(f"/classes/{first['id']}/projects", professor, name="Field Work")
    two = post(f"/classes/{second['id']}/projects", professor, name="Mapping")
    shared = post(f"/classes/{other['id']}/projects", professor_b, name="Lab Notes")
    standalone = post("/projects", professor, name="Personal Notes")
    for user_id in (student_id, partner_id, professor_b_id):
        post(f"/projects/{one['id']}/members", professor, user_id=user_id)

    def task(project, headers, name, **payload):
        return post(f"/projects/{project['id']}/tasks", headers, title=name, **payload)

    task(one, professor, "Assigned Today", assignee_id=student_id, due_date="2026-11-30")
    task(one, professor, "Assigned Complete", assignee_id=student_id, status="Completed", due_date="2026-11-25")
    task(one, professor, "Partner Deadline", assignee_id=partner_id, status="In Progress", due_date="2026-12-02")
    task(two, professor, "Unassigned Overdue", due_date="2026-11-28")
    task(two, professor, "No Date")
    task(shared, professor_b, "Other Course", due_date="2026-11-30")
    task(standalone, professor, "Outside Teaching Scope", status="Completed")

    today = date(2026, 11, 30)
    reads = SessionReads(api, student)
    own = load_task_entries(reads, reads.get_projects(), personal=True, student_id=student_id, today=today)
    assert {entry.task["title"] for entry in own} == {"Assigned Today", "Assigned Complete"}
    assert summarize(own).percentage == 50
    upcoming, overdue = deadline_entries(own)
    assert [entry.task["title"] for entry in upcoming] == ["Assigned Today"]
    assert not overdue
    assert api.get(f"/projects/{two['id']}/tasks", headers=student).status_code == 404
    assert api.get(f"/projects/{one['id']}/tasks").status_code == 401

    reads = SessionReads(api, partner)
    partner_entries = load_task_entries(
        reads, reads.get_projects(), personal=True, student_id=partner_id, today=today,
    )
    assert [entry.task["title"] for entry in partner_entries] == ["Partner Deadline"]

    reads = SessionReads(api, professor)
    assert {project["id"] for project in reads.get_projects()} == {one["id"], two["id"], standalone["id"]}
    taught = projects_for_classes(reads, reads.get_classes())
    teaching = load_task_entries(reads, taught, today=today)
    assert summarize(teaching).percentage == 20
    upcoming, overdue = deadline_entries(teaching)
    assert [entry.task["title"] for entry in upcoming] == ["Assigned Today", "Partner Deadline"]
    assert [entry.task["title"] for entry in overdue] == ["Unassigned Overdue"]

    reads = SessionReads(api, professor_b)
    assert {project["id"] for project in reads.get_projects()} == {one["id"], shared["id"]}
    taught = projects_for_classes(reads, reads.get_classes())
    assert [entry.task["title"] for entry in load_task_entries(reads, taught, today=today)] == ["Other Course"]
