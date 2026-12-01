import os
from pathlib import Path
import subprocess
import sys

import pytest
from sqlalchemy import text


@pytest.mark.parametrize("starting_revision", ["54ef9b21c670", "8d241b6c512e"])
def test_joined_migration_preserves_existing_records(postgres_engine, starting_revision):
    root = Path(__file__).resolve().parents[2]
    schema = f"upgrade_{starting_revision}"
    url = postgres_engine.url
    env = dict(
        os.environ,
        POSTGRES_HOST=url.host, POSTGRES_PORT=str(url.port), POSTGRES_USER=url.username,
        POSTGRES_PASSWORD=url.password, POSTGRES_DB=url.database,
        PGOPTIONS=f"-c search_path={schema}",
    )

    def alembic(*args):
        subprocess.run(
            [sys.executable, "-m", "alembic", *args], cwd=root, env=env, check=True, timeout=60,
        )

    with postgres_engine.begin() as db:
        db.execute(text(f"CREATE SCHEMA {schema}"))
    try:
        alembic("upgrade", starting_revision)
        with postgres_engine.begin() as db:
            db.execute(text(f"SET LOCAL search_path = {schema}"))
            teacher = db.scalar(text(
                "INSERT INTO users (name, email, account_role) "
                "VALUES ('Migration Teacher', 'teacher@example.com', 'Professor') RETURNING id"
            ))
            student = db.scalar(text(
                "INSERT INTO users (name, email, account_role) "
                "VALUES ('Migration Student', 'student@example.com', 'Student') RETURNING id"
            ))
            course_ids = [
                db.scalar(text(
                    "INSERT INTO classes (course_name, crn, semester, professor_id) "
                    "VALUES ('Migration course', :crn, 'Fall 2026', :teacher) RETURNING id"
                ), {"crn": crn, "teacher": teacher})
                for crn in ("12000", "12001")
            ]
            db.execute(text(
                "INSERT INTO class_roster (class_id, student_id) VALUES (:course, :student)"
            ), {"course": course_ids[0], "student": student})
            project_id = db.scalar(text(
                "INSERT INTO projects (name, description, class_id) "
                "VALUES ('Migration project', '', :course) RETURNING id"
            ), {"course": course_ids[0]})
            db.execute(text(
                "INSERT INTO project_memberships (project_id, user_id, project_role) "
                "VALUES (:project, :student, 'Owner')"
            ), {"project": project_id, "student": student})
            task_columns = "project_id, title, is_complete"
            task_values = ":project, 'Migration task', true"
            if starting_revision == "54ef9b21c670":
                task_columns += ", status, due_date"
                task_values += ", 'Completed', '2026-12-01'"
            task_id = db.scalar(text(
                f"INSERT INTO tasks ({task_columns}) VALUES ({task_values}) RETURNING id"
            ), {"project": project_id})
            if starting_revision == "54ef9b21c670":
                db.execute(text(
                    "INSERT INTO project_files (project_id, uploaded_by_id, original_filename, "
                    "storage_key, size_bytes, content_type) "
                    "VALUES (:project, :student, 'notes.txt', :key, 4, 'text/plain')"
                ), {"project": project_id, "student": student, "key": "a" * 32})
                previous_codes = None
            else:
                previous_codes = db.scalars(text("SELECT enrollment_code FROM classes ORDER BY id")).all()

        alembic("upgrade", "head")
        alembic("check")
        with postgres_engine.begin() as db:
            db.execute(text(f"SET LOCAL search_path = {schema}"))
            assert db.scalar(text("SELECT version_num FROM alembic_version")) == "c18220ef3ae1"
            codes = db.scalars(text("SELECT enrollment_code FROM classes ORDER BY id")).all()
            assert len(set(codes)) == 2 and all(codes)
            if previous_codes is not None:
                assert codes == previous_codes
            assert db.scalar(text("SELECT student_id FROM class_roster")) == student
            assert db.scalar(text("SELECT user_id FROM project_memberships")) == student
            assert db.scalar(text("SELECT class_id FROM projects")) == course_ids[0]
            assert db.scalar(text("SELECT status FROM tasks WHERE id = :id"), {"id": task_id}) == "Completed"
            if starting_revision == "54ef9b21c670":
                assert db.scalar(text("SELECT storage_key FROM project_files")) == "a" * 32
                assert str(db.scalar(text("SELECT due_date FROM tasks"))) == "2026-12-01"
    finally:
        with postgres_engine.begin() as db:
            db.execute(text(f"DROP SCHEMA {schema} CASCADE"))
