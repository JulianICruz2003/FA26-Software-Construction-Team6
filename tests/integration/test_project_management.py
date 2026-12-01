import pytest
from sqlalchemy import func, select

from server.models import ClassRoster, CourseClass, Project, ProjectFile, ProjectMembership, Task, User


@pytest.fixture
def class_project(api, account_session):
    _, teacher = account_session("Morgan Field", "Professor")
    owner_id, owner = account_session("Sam Field")
    member_id, member = account_session("Alex Field")
    guest_id, guest = account_session("Robin Field", "Professor")
    _, outsider = account_session("Casey Field")
    course = api.post("/classes", headers=teacher, json={
        "course_name": "Field Methods", "crn": "11503", "semester": "Fall 2026",
    }).json()
    for student in (owner, member):
        response = api.post("/classes/join", headers=student, json={
            "enrollment_code": course["enrollment_code"],
        })
        assert response.status_code == 201
    response = api.post(f"/classes/{course['id']}/projects", headers=owner, json={
        "name": "Field survey", "deadline": "2026-12-30",
    })
    assert response.status_code == 201
    path = f"/projects/{response.json()['id']}"
    for user_id in (member_id, guest_id):
        assert api.post(f"{path}/members", headers=owner, json={"user_id": user_id}).status_code == 201
    return course, path, teacher, owner_id, owner, member_id, member, guest, outsider


def test_project_edit_and_delete_preserve_related_data(api, class_project, db_connection, tmp_path, monkeypatch):
    course, path, teacher, owner_id, owner, member_id, member, guest, outsider = class_project
    monkeypatch.setenv("PROJECT_FILES_STORAGE_DIR", str(tmp_path))
    task = api.post(f"{path}/tasks", headers=owner, json={
        "title": "Map site", "status": "Completed", "assignee_id": member_id,
    }).json()
    upload = api.post(f"{path}/files", headers=member, files={"file": ("map.txt", b"map")})
    assert upload.status_code == 201
    file_id = upload.json()["id"]
    members = api.get(f"{path}/members", headers=owner).json()
    project_id = int(path.rsplit("/", 1)[1])

    for headers, status in (({}, 401), (outsider, 404), (member, 403), (guest, 403)):
        assert api.patch(path, headers=headers, json={"name": "Blocked"}).status_code == status
        assert api.delete(path, headers=headers).status_code == status
    for invalid in ({"name": " "}, {"name": None}, {"deadline": "yesterday"}, {"class_id": 1}, {}):
        assert api.patch(path, headers=owner, json=invalid).status_code == 422

    updated = api.patch(path, headers=owner, json={
        "name": "Updated survey", "description": "Field notes", "deadline": None, "team_name": "Research",
    })
    assert updated.status_code == 200, updated.text
    assert updated.json()["id"] == project_id
    assert updated.json()["class_id"] == course["id"]
    assert "enrollment_code" not in updated.json()["course"]
    assert updated.json()["deadline"] is None
    assert api.patch(path, headers=teacher, json={"team_name": None}).json()["team_name"] is None
    assert db_connection.scalar(select(Project.name).where(Project.id == project_id)) == "Updated survey"
    assert api.get(f"{path}/tasks", headers=owner).json() == [task]
    assert api.get(f"{path}/members", headers=owner).json() == members

    rejected = api.delete(path, headers=teacher)
    assert rejected.status_code == 409
    assert "Remove all shared files" in rejected.json()["detail"]
    assert db_connection.scalar(select(ProjectFile.id).where(ProjectFile.project_id == project_id)) == file_id
    assert api.get(f"{path}/files/{file_id}/download", headers=teacher).content == b"map"
    assert api.get(f"{path}/tasks", headers=owner).json() == [task]
    assert api.get(f"{path}/members", headers=owner).json() == members

    assert api.delete(f"{path}/files/{file_id}", headers=teacher).status_code == 204
    assert api.delete(path, headers=teacher).status_code == 204
    assert list(tmp_path.iterdir()) == []
    for model in (Task, ProjectMembership, ProjectFile):
        assert db_connection.scalar(select(model.id).where(model.project_id == project_id)) is None
    assert db_connection.scalar(select(CourseClass.id).where(CourseClass.id == course["id"])) == course["id"]
    assert db_connection.scalar(select(User.id).where(User.id == owner_id)) == owner_id
    assert db_connection.scalar(select(func.count()).select_from(ClassRoster)) == 2
    assert api.get("/projects", headers=owner).json() == []
    assert api.delete(path, headers=teacher).status_code == 404


def test_project_membership_management_and_withdrawal(api, class_project, account_session):
    course, path, teacher, _, owner, member_id, member, guest, _ = class_project
    candidate_id, candidate = account_session("Terry Field")
    members_path = f"{path}/members"
    task_path = f"{path}/tasks"
    owner_record, member_record, _ = api.get(members_path, headers=owner).json()
    for headers in (member, guest):
        assert api.post(members_path, headers=headers, json={"user_id": candidate_id}).status_code == 403
        assert api.delete(f"{members_path}/{member_record['id']}", headers=headers).status_code == 403
    assert api.post(members_path, headers=teacher, json={
        "user_id": candidate_id, "project_role": "Owner",
    }).status_code == 422
    added = api.post(members_path, headers=teacher, json={
        "user_id": candidate_id, "project_role": "Team Lead",
    })
    assert added.status_code == 201
    assert api.post(members_path, headers=candidate, json={"user_id": candidate_id}).status_code == 403
    assert api.delete(f"{members_path}/{owner_record['id']}", headers=teacher).status_code == 409

    task = api.post(task_path, headers=owner, json={"title": "Record notes", "assignee_id": member_id}).json()
    assert api.delete(f"/classes/{course['id']}/enrollment", headers=member).status_code == 204
    assert api.get("/classes", headers=member).json() == []
    assert api.get("/projects", headers=member).status_code == 200
    assert api.get(task_path, headers=member).json() == [task]
    assert api.delete(f"{members_path}/{member_record['id']}", headers=teacher).status_code == 204
    assert api.patch(f"{task_path}/{task['id']}", headers=member, json={"status": "Completed"}).status_code == 404
    cleared = api.get(task_path, headers=owner).json()[0]
    assert cleared["assignee_id"] is None
    assert cleared["assigned_at"] is None

    # Owner deletion is independent of class enrollment.
    assert api.delete(f"/classes/{course['id']}/enrollment", headers=owner).status_code == 204
    assert len(api.get("/projects", headers=owner).json()) == 1
    assert api.delete(path, headers=owner).status_code == 204
