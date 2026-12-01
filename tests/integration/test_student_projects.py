import pytest

from server.models import Project


@pytest.mark.parametrize(("method", "path", "payload"), [
    ("GET", "/classes", None),
    ("GET", "/classes/1/roster", None),
    ("POST", "/classes/1/projects", {"name": "Survey"}),
    ("GET", "/projects", None),
    ("POST", "/projects", {"name": "Survey"}),
    ("GET", "/projects/1/tasks", None),
    ("POST", "/projects/1/tasks", {"title": "Review"}),
    ("PATCH", "/projects/1/tasks/1", {"is_complete": True}),
    ("GET", "/projects/1/members", None),
    ("POST", "/projects/1/members", {"user_id": 1}),
    ("DELETE", "/projects/1/members/1", None),
])
def test_class_and_project_routes_require_session(api, method, path, payload):
    response = api.request(method, path, json=payload)
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_enrollment_membership_and_professor_access(api, account_session, db_connection):
    alice_id, alice = account_session("Alice Survey")
    bob_id, bob = account_session("Bob Survey")
    _, outsider = account_session("Casey Survey")
    _, professor = account_session("Dana Survey", "Professor")
    _, other_professor = account_session("Erin Survey", "Professor")

    def post(path, headers, **payload):
        response = api.post(path, headers=headers, json=payload)
        assert response.status_code == 201, response.text
        return response.json()

    def names(path, headers):
        response = api.get(path, headers=headers)
        assert response.status_code == 200, response.text
        return [project["name"] for project in response.json()]

    course = post("/classes", professor, course_name="Field Methods", crn="12345", semester="Fall 2026")
    other_course = post("/classes", other_professor, course_name="Mapping", crn="56789", semester="Fall 2026")
    course_path = f"/classes/{course['id']}"
    for headers in (alice, bob):
        post("/classes/join", headers, enrollment_code=course["enrollment_code"])
    post("/classes/join", bob, enrollment_code=other_course["enrollment_code"])

    student_course = {key: value for key, value in course.items() if key != "enrollment_code"}
    assert api.get("/classes", headers=alice, params={"student_id": bob_id}).json() == [student_course]
    assert api.get("/classes", headers=outsider).json() == []
    assert api.get("/classes", headers=professor).json() == [course]
    roster = api.get(f"{course_path}/roster", headers=professor)
    assert roster.status_code == 200
    assert [student["id"] for student in roster.json()] == [alice_id, bob_id]
    assert api.get(f"{course_path}/roster", headers=alice).status_code == 403
    assert api.get(f"{course_path}/roster", headers=other_professor).status_code == 404
    assert api.post(f"{course_path}/projects", headers=outsider, json={"name": "Unenrolled"}).status_code == 403

    standalone = post("/projects", alice, name="Personal Survey")
    class_project = post(f"{course_path}/projects", alice, name="Class Survey")
    professor_project = post(f"{course_path}/projects", professor, name="Professor Survey")
    assert standalone["class_id"] is standalone["course"] is None
    assert class_project["class_id"] == course["id"]
    assert class_project["course"] == {key: course[key] for key in ("id", "course_name", "crn", "semester")}

    db_connection.execute(Project.__table__.insert().values([
        {"name": "Legacy standalone", "class_id": None},
        {"name": "Legacy class project", "class_id": course["id"]},
    ]))
    assert names("/projects", alice) == ["Class Survey", "Personal Survey"]
    assert names("/projects", bob) == []
    assert names("/projects", outsider) == []
    assert names("/projects", professor) == ["Legacy class project", "Professor Survey", "Class Survey"]
    assert names("/projects", other_professor) == []

    for project in (standalone, class_project, professor_project):
        members = f"/projects/{project['id']}/members"
        owner_headers = professor if project == professor_project else alice
        team = api.get(members, headers=owner_headers).json()
        assert len(team) == 1 and team[0]["project_role"] == "Owner"
        assert api.delete(f"{members}/{team[0]['id']}", headers=owner_headers).status_code == 409

    workspace = f"/projects/{class_project['id']}"
    task = post(f"{workspace}/tasks", alice, title="Review measurements")
    task_path = f"{workspace}/tasks/{task['id']}"
    assert api.get(f"{workspace}/tasks", headers=professor).json() == [task]
    assert api.get(f"{workspace}/members", headers=professor).status_code == 200
    assert api.get(f"{workspace}/tasks", headers=bob).status_code == 404
    assert api.post(f"{workspace}/tasks", headers=bob, json={"title": "Write summary"}).status_code == 404
    assert api.patch(task_path, headers=bob, json={"is_complete": True}).status_code == 404
    assert api.get(f"{workspace}/members", headers=bob).status_code == 404
    assert api.post(f"{workspace}/members", headers=bob, json={"user_id": bob_id}).status_code == 404
    assert api.get(f"/projects/{standalone['id']}/tasks", headers=professor).status_code == 404

    member = post(f"{workspace}/members", professor, user_id=bob_id)
    assert names("/projects", bob) == ["Class Survey"]
    updated = api.patch(task_path, headers=bob, json={"is_complete": True})
    assert updated.status_code == 200 and updated.json()["is_complete"]
    member_path = f"{workspace}/members/{member['id']}"
    assert api.delete(member_path, headers=outsider).status_code == 404
    assert api.delete(member_path, headers=alice).status_code == 204
    assert names("/projects", bob) == []
