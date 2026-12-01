from uuid import uuid4

from sqlalchemy import func, select

from server.models import ClassRoster


def test_join_roster_and_leave(api, account_session, db_connection):
    _, professor = account_session("Class Professor", "Professor")
    _, other_professor = account_session("Other Professor", "Professor")
    student_id, student = account_session("Enrolled Student")
    _, other_student = account_session("Other Student")
    class_fields = {"course_name": "Field Methods", "crn": "12345", "semester": "Fall 2026"}
    created = api.post("/classes", headers=professor, json=class_fields)
    assert created.status_code == 201
    assert created.headers["Cache-Control"] == "no-store"
    course = created.json()
    assert api.post("/classes", headers=professor, json=class_fields).status_code == 409
    second = api.post("/classes", headers=professor, json={**class_fields, "crn": "12346"})
    assert second.status_code == 201
    assert second.json()["enrollment_code"] != course["enrollment_code"]
    join = {"enrollment_code": course["enrollment_code"]}
    enrollment_path = f"/classes/{course['id']}/enrollment"
    roster_path = f"/classes/{course['id']}/roster"

    assert api.get(roster_path, headers=professor).json() == []
    assert api.get(roster_path, headers=other_professor).status_code == 404
    assert api.get(roster_path, headers=student).status_code == 403
    assert api.post("/classes/join", json=join).status_code == 401
    assert api.post("/classes/join", headers=professor, json=join).status_code == 403
    assert api.post("/classes/join", headers=student, json={"enrollment_code": "bad"}).status_code == 422
    assert api.post("/classes/join", headers=student, json={"enrollment_code": str(uuid4())}).status_code == 404
    assert api.post("/classes/join", headers=student, json=class_fields).status_code == 422

    joined = api.post("/classes/join", headers=student, json=join)
    assert joined.status_code == 201
    assert "enrollment_code" not in joined.json()
    assert api.post("/classes/join", headers=student, json=join).status_code == 409
    assert api.get("/classes", headers=student).json() == [joined.json()]
    taught_classes = api.get("/classes", headers=professor)
    assert taught_classes.headers["Cache-Control"] == "no-store"
    assert taught_classes.json() == [second.json(), course]
    roster_response = api.get(roster_path, headers=professor)
    assert roster_response.headers["Cache-Control"] == "no-store"
    roster = roster_response.json()
    assert [entry["id"] for entry in roster] == [student_id]
    assert db_connection.scalar(select(func.count()).select_from(ClassRoster)) == 1

    assert api.delete(enrollment_path).status_code == 401
    assert api.delete(enrollment_path, headers=professor).status_code == 403
    assert api.delete(enrollment_path, headers=other_student).status_code == 404
    assert api.get(roster_path, headers=professor).json() == roster
    left = api.delete(enrollment_path, headers=student)
    assert left.status_code == 204 and not left.content
    assert api.delete(enrollment_path, headers=student).status_code == 404
    assert api.get("/classes", headers=student).json() == []
    assert api.get(roster_path, headers=professor).json() == []
    assert db_connection.scalar(select(func.count()).select_from(ClassRoster)) == 0
    assert api.post("/classes/join", headers=student, json=join).status_code == 201
