from uuid import UUID

import pytest
from sqlalchemy import text

from server.models import ClassRoster, CourseClass, Project


CLASS_FIELDS = {"course_name": "Field Methods", "crn": "01234", "semester": "Fall 2026"}


def public_course(course):
    return {key: value for key, value in course.items() if key != "enrollment_code"}


@pytest.fixture
def managed_class(api, account_session):
    _, professor = account_session("Robin North", "Professor")
    student_id, student = account_session("Sam North")
    course = api.post("/classes", headers=professor, json=CLASS_FIELDS)
    assert course.status_code == 201, course.text
    course = course.json()
    enrollment = api.post("/classes/join", headers=student, json={
        "enrollment_code": course["enrollment_code"],
    })
    assert enrollment.status_code == 201, enrollment.text
    return f"/classes/{course['id']}", course, professor, student, student_id


@pytest.mark.parametrize("method", ["PUT", "DELETE"])
@pytest.mark.parametrize(("caller", "expected"), [
    ("anonymous", 401), ("student", 403), ("colleague", 404), ("missing", 404),
])
def test_class_management_rejects_unauthorized_or_missing_class(
    api, account_session, managed_class, method, caller, expected,
):
    path, course, professor, student, student_id = managed_class
    _, colleague = account_session("Casey North", "Professor")
    headers = {"anonymous": {}, "student": student, "colleague": colleague, "missing": professor}
    if caller == "missing":
        path = "/classes/2147483647"
    response = api.request(
        method, path, headers=headers[caller], json=CLASS_FIELDS if method == "PUT" else None,
    )
    assert response.status_code == expected
    assert api.get("/classes", headers=professor).json() == [course]
    assert api.get("/classes", headers=student).json() == [public_course(course)]


@pytest.mark.parametrize(("field", "value"), [
    ("course_name", ""), ("course_name", " \t "), ("course_name", "A" * 151),
    ("crn", "1234"), ("crn", "１２３４５"), ("crn", "12x45"),
    ("semester", "Winter 2026"), ("semester", "Fall 2101"),
])
def test_invalid_class_update_preserves_existing_record(api, managed_class, field, value):
    path, course, professor, _, _ = managed_class
    response = api.put(path, headers=professor, json=dict(CLASS_FIELDS, **{field: value}))
    assert response.status_code == 422
    assert api.get("/classes", headers=professor).json() == [course]


def test_edit_class_preserves_enrollments_and_project_access(api, db_connection, managed_class):
    path, course, professor, student, student_id = managed_class
    project = api.post(f"{path}/projects", headers=student, json={"name": "River Survey"})
    assert project.status_code == 201, project.text
    project_id = project.json()["id"]

    edits = {"course_name": "  River Science  ", "crn": "01235", "semester": "Spring 2027"}
    response = api.put(path, headers=professor, json=edits)
    assert response.status_code == 200, response.text
    updated = dict(course, **dict(edits, course_name="River Science"))
    assert response.json() == public_course(updated)
    row = db_connection.execute(
        CourseClass.__table__.select().where(CourseClass.id == course["id"])
    ).mappings().one()
    assert dict(row) == dict(updated, enrollment_code=UUID(course["enrollment_code"]))
    assert api.get("/classes", headers=professor).json() == [updated]
    assert api.get("/classes", headers=student).json() == [public_course(updated)]
    assert [student["id"] for student in api.get(f"{path}/roster", headers=professor).json()] == [
        student_id
    ]
    for headers in (professor, student):
        projects = api.get("/projects", headers=headers).json()
        assert [(p["id"], p["class_id"], p["course"]["course_name"]) for p in projects] == [
            (project_id, course["id"], "River Science")
        ]


def test_class_edit_crn_must_be_unique_within_semester(api, managed_class):
    path, course, professor, _, _ = managed_class
    duplicate = dict(CLASS_FIELDS, course_name="River Science", crn="01235")
    assert api.post("/classes", headers=professor, json=duplicate).status_code == 201

    response = api.put(path, headers=professor, json=duplicate)
    assert response.status_code == 409
    assert "CRN" in response.json()["detail"]
    assert course in api.get("/classes", headers=professor).json()
    response = api.put(path, headers=professor, json=dict(duplicate, semester="Spring 2027"))
    assert response.status_code == 200
    assert response.json()["id"] == course["id"]
    assert response.json()["crn"] == duplicate["crn"]


@pytest.mark.parametrize("dependency", [None, "project", "foreign_key"])
def test_delete_class_is_atomic(api, db_connection, managed_class, dependency):
    path, course, professor, student, student_id = managed_class
    class_id = course["id"]
    if dependency == "project":
        response = api.post(f"{path}/projects", headers=student, json={"name": "River Survey"})
        assert response.status_code == 201, response.text
        project_id = response.json()["id"]
    elif dependency == "foreign_key":
        # Trigger the database failure after enrollment rows have been deleted.
        db_connection.execute(text(
            "CREATE TABLE class_delete_test_dependency (class_id integer REFERENCES classes(id))"
        ))
        db_connection.execute(text(
            "INSERT INTO class_delete_test_dependency VALUES (:class_id)"
        ), {"class_id": class_id})

    response = api.delete(path, headers=professor)
    assert response.status_code == (409 if dependency else 204)
    enrollment = db_connection.scalar(
        ClassRoster.__table__.select().where(
            ClassRoster.class_id == class_id, ClassRoster.student_id == student_id,
        )
    )
    if dependency:
        assert enrollment == class_id
        assert api.get("/classes", headers=student).json() == [public_course(course)]
    else:
        assert enrollment is None
        assert api.get("/classes", headers=student).json() == []
        assert api.get("/classes", headers=professor).json() == []
        join = api.post("/classes/join", headers=student, json={
            "enrollment_code": course["enrollment_code"],
        })
        assert join.status_code == 404
    if dependency == "project":
        assert db_connection.scalar(
            Project.__table__.select().where(Project.id == project_id)
        ) == project_id
        assert "projects" in response.json()["detail"]
