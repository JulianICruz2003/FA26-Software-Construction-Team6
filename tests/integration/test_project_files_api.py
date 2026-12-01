from urllib.parse import quote

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select, text, update
from sqlalchemy.exc import IntegrityError

from server.database import get_session
from server.main import app
from server.models import Project, ProjectFile, User
from server.routes.project_files import router


@pytest.fixture
def storage(tmp_path, monkeypatch):
    root = tmp_path / "uploads"
    monkeypatch.setenv("PROJECT_FILES_STORAGE_DIR", str(root))
    monkeypatch.setenv("PROJECT_FILES_MAX_BYTES", "32")
    return root


@pytest.fixture
def project_team(api, account_session):
    owner_id, owner = account_session("Robin Vale")
    member_id, member = account_session("Sam Vale")
    _, outsider = account_session("Alex Vale")
    response = api.post("/projects", headers=owner, json={"name": "Field Survey"})
    assert response.status_code == 201
    project_id = response.json()["id"]
    add_member(api, project_id, owner, member_id)
    return project_id, owner_id, owner, member_id, member, outsider


def add_member(api, project_id, owner, user_id):
    response = api.post(f"/projects/{project_id}/members", headers=owner, json={"user_id": user_id})
    assert response.status_code == 201, response.text


def files(project_id):
    return f"/projects/{project_id}/files"


def upload(api, project_id, headers, name="Field notes.txt", data=b"\x00hello", **form):
    return api.post(
        files(project_id), headers=headers, files={"file": (name, data, "text/html")}, data=form,
    )


def test_upload_download_persistence_and_dynamic_user_names(api, db_connection, storage, project_team):
    project, owner_id, owner, member_id, member, _ = project_team
    name = "Résumé draft.pdf"
    first_bytes = b"\x00\r\nproject one\xff"
    second_bytes = b"another file"
    first = upload(api, project, owner, name, first_bytes, uploaded_by_id=member_id, uploaded_by_name="Impostor")
    second = upload(api, project, member, name, second_bytes)
    assert first.status_code == second.status_code == 201
    one, two = first.json(), second.json()
    assert one["original_filename"] == two["original_filename"] == name
    assert (one["uploaded_by_id"], one["uploaded_by_name"]) == (owner_id, "Robin Vale")
    assert (two["uploaded_by_id"], two["uploaded_by_name"]) == (member_id, "Sam Vale")
    assert one["content_type"] == "application/pdf"
    assert one["size_bytes"] == len(first_bytes)
    assert one["uploaded_at"].endswith("Z")
    assert "storage_key" not in one
    records = db_connection.execute(select(ProjectFile.storage_key, ProjectFile.size_bytes)
                                    .order_by(ProjectFile.id)).all()
    assert len(records) == 2
    assert len({record.storage_key for record in records}) == 2
    for record, expected in zip(records, (first_bytes, second_bytes), strict=True):
        assert record.size_bytes == len(expected)
        assert (storage / record.storage_key).read_bytes() == expected

    db_connection.execute(update(User).where(User.id == owner_id).values(name="Robin River"))
    fresh = FastAPI()
    fresh.include_router(router)
    fresh.dependency_overrides[get_session] = app.dependency_overrides[get_session]
    with TestClient(fresh) as restarted:
        response = restarted.get(files(project), headers=member)
        assert response.status_code == 200
        listed = response.json()
        assert [row["id"] for row in listed] == [two["id"], one["id"]]
        assert [row["uploaded_by_name"] for row in listed] == ["Sam Vale", "Robin River"]
        assert [row["can_delete"] for row in listed] == [True, False]
        for row, data in zip(listed, (second_bytes, first_bytes), strict=True):
            response = restarted.get(f"{files(project)}/{row['id']}/download", headers=member)
            assert response.status_code == 200
            assert response.content == data
            assert response.headers["content-disposition"] == f"attachment; filename*=UTF-8''{quote(name)}"
            assert response.headers["content-type"] == "application/octet-stream"


def test_project_and_file_isolation(api, storage, project_team):
    project, _, owner, _, member, outsider = project_team
    created = upload(api, project, owner).json()
    file = f"{files(project)}/{created['id']}"
    second_project = api.post("/projects", headers=owner, json={"name": "Other Project"}).json()["id"]
    wrong_file = f"{files(second_project)}/{created['id']}"
    assert api.get(files(second_project), headers=owner).json() == []
    assert api.get(f"{wrong_file}/download", headers=owner).status_code == 404
    assert api.delete(wrong_file, headers=owner).status_code == 404
    for headers, expected in (({}, 401), (outsider, 404)):
        assert api.get(files(project), headers=headers).status_code == expected
        assert upload(api, project, headers).status_code == expected
        assert api.get(f"{file}/download", headers=headers).status_code == expected
        assert api.delete(file, headers=headers).status_code == expected
    assert api.delete(file, headers=member).status_code == 403
    assert len(list(storage.iterdir())) == 1


def test_uploaders_owners_and_teaching_professors_can_delete(api, storage, project_team, account_session):
    project, owner_id, owner, member_id, member, _ = project_team
    intro = upload(api, project, member).json()
    assert api.delete(f"{files(project)}/{intro['id']}", headers=member).status_code == 204
    second = upload(api, project, member).json()
    assert api.delete(f"{files(project)}/{second['id']}", headers=owner).status_code == 204
    assert api.get(files(project), headers=member).json() == []
    assert list(storage.iterdir()) == []

    _, teacher = account_session("Casey Vale", "Professor")
    guest_id, guest = account_session("Taylor Vale", "Professor")
    course = api.post("/classes", headers=teacher, json={
        "course_name": "Survey Methods", "crn": "19023", "semester": "Fall 2026",
    }).json()
    for headers in (owner, member):
        enrolled = api.post("/classes/join", headers=headers, json={
            "crn": course["crn"], "semester": course["semester"],
        })
        assert enrolled.status_code == 201
    class_project = api.post(f"/classes/{course['id']}/projects", headers=owner,
                             json={"name": "Class Survey"}).json()["id"]
    add_member(api, class_project, owner, guest_id)
    created = upload(api, class_project, owner).json()
    path = f"{files(class_project)}/{created['id']}"
    assert api.get(files(class_project), headers=member).status_code == 404
    assert api.get(f"{path}/download", headers=member).status_code == 404
    assert api.get(files(class_project), headers=guest).json()[0]["can_delete"] is False
    assert api.delete(path, headers=guest).status_code == 403
    guest_upload = upload(api, class_project, guest).json()
    assert api.delete(f"{files(class_project)}/{guest_upload['id']}", headers=guest).status_code == 204
    assert api.get(files(class_project), headers=teacher).json()[0]["can_delete"] is True
    assert api.get(f"{path}/download", headers=teacher).content == b"\x00hello"
    assert api.delete(path, headers=teacher).status_code == 204
    assert upload(api, class_project, teacher).status_code == 201


@pytest.mark.parametrize("name", ["../notes", "..\\notes", "/notes", "C:\\notes", "..", "CON.txt"])
def test_unsafe_filenames_are_rejected(api, storage, project_team, name):
    project, _, owner, *_ = project_team
    assert upload(api, project, owner, name).status_code == 422
    assert not storage.exists()


def test_actual_upload_limit_and_storage_failures(api, storage, project_team):
    project, _, owner, *_ = project_team
    assert upload(api, project, owner, data=b"x" * 33).status_code == 413
    assert not list(storage.iterdir())
    assert upload(api, project, owner, data=b"x" * 32).status_code == 201
    storage.rename(storage.with_name("moved"))
    storage.write_text("unavailable")
    assert upload(api, project, owner).status_code == 503


def test_database_upload_failure_cleans_storage(api, db_connection, storage, project_team):
    project, _, owner, *_ = project_team
    db_connection.execute(text("ALTER TABLE project_files ADD CHECK (size_bytes = 0)"))
    with pytest.raises(IntegrityError):
        upload(api, project, owner)
    assert not list(storage.iterdir())
    assert api.get(files(project), headers=owner).json() == []


def test_failed_delete_restores_contents_and_metadata(api, db_connection, storage, project_team):
    project, _, owner, *_ = project_team
    file_id = upload(api, project, owner).json()["id"]
    path = f"{files(project)}/{file_id}"
    db_connection.execute(text("CREATE TABLE file_dependency (file_id integer REFERENCES project_files(id))"))
    db_connection.execute(text("INSERT INTO file_dependency VALUES (:id)"), {"id": file_id})
    with pytest.raises(IntegrityError):
        api.delete(path, headers=owner)
    assert len(list(storage.iterdir())) == 1
    assert api.get(f"{path}/download", headers=owner).content == b"\x00hello"
    assert api.get(files(project), headers=owner).json()[0]["id"] == file_id
    with pytest.raises(IntegrityError), db_connection.begin_nested():
        db_connection.execute(Project.__table__.delete().where(Project.id == project))


def test_missing_content_and_failed_final_cleanup_are_reported(api, storage, project_team, monkeypatch):
    project, _, owner, *_ = project_team
    file_id = upload(api, project, owner).json()["id"]
    path = f"{files(project)}/{file_id}"
    original, = storage.iterdir()
    backup = original.with_suffix(".backup")
    original.rename(backup)
    assert api.get(f"{path}/download", headers=owner).status_code == 404
    assert api.delete(path, headers=owner).status_code == 404
    assert api.get(files(project), headers=owner).json()[0]["id"] == file_id
    backup.rename(original)

    path_type = type(original)
    unlink = path_type.unlink

    def fail_pending(target, *args, **kwargs):
        if target.suffix == ".deleting":
            raise PermissionError("storage unavailable")
        return unlink(target, *args, **kwargs)

    monkeypatch.setattr(path_type, "unlink", fail_pending)
    response = api.delete(path, headers=owner)
    assert response.status_code == 503
    assert "cleanup is pending" in response.json()["detail"]
    assert api.get(files(project), headers=owner).json() == []
    assert original.with_suffix(".deleting").read_bytes() == b"\x00hello"
