"""Authenticated file operations scoped to the project in the URL."""

import logging
import mimetypes
import os
from datetime import UTC
from email.message import Message
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session
from starlette.background import BackgroundTask
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from starlette.responses import StreamingResponse

from server.auth import require_session
from server.database import get_session
from server.file_storage import (
    CHUNK_SIZE, FileStorage, UploadTooLarge, checked_filename, project_file_storage,
)
from server.models import AuthSession, CourseClass, Project, ProjectFile, ProjectMembership, User
from server.project_access import OWNER_ROLE, require_project
from server.schemas import ProjectFileRead


router = APIRouter(prefix="/projects/{project_id}/files", tags=["Project Files"])
logger = logging.getLogger(__name__)

Database = Annotated[Session, Depends(get_session)]
SessionUser = Annotated[AuthSession, Depends(require_session)]
AccessibleProject = Annotated[Project, Depends(require_project)]
Storage = Annotated[FileStorage, Depends(project_file_storage)]


def can_manage_files(db, project, user):
    if user.account_role == "Professor" and project.class_id is not None:
        course = db.get(CourseClass, project.class_id)
        if course is not None and course.professor_id == user.id:
            return True
    return db.scalar(
        select(ProjectMembership.id).where(
            ProjectMembership.project_id == project.id,
            ProjectMembership.user_id == user.id,
            ProjectMembership.project_role == OWNER_ROLE,
        )
    ) is not None


def metadata(file, uploader_name, user_id, manages_files):
    return ProjectFileRead(
        id=file.id,
        project_id=file.project_id,
        uploaded_by_id=file.uploaded_by_id,
        uploaded_by_name=uploader_name,
        original_filename=file.original_filename,
        size_bytes=file.size_bytes,
        content_type=file.content_type,
        uploaded_at=file.uploaded_at.astimezone(UTC),
        can_delete=manages_files or file.uploaded_by_id == user_id,
    )


def project_file(db, project, file_id, *, shared=False):
    query = select(ProjectFile).where(ProjectFile.id == file_id, ProjectFile.project_id == project.id)
    file = db.scalar(query.with_for_update(read=shared))
    if file is None:
        raise HTTPException(404, "Project file not found.")
    return file


def storage_error():
    return HTTPException(503, "Project file storage is unavailable.")


def commit_outcome_unknown(error):
    # A lost connection during COMMIT may mean PostgreSQL committed the change.
    return isinstance(error, DBAPIError) and error.connection_invalidated


@router.get("", response_model=list[ProjectFileRead])
def list_files(project: AccessibleProject, auth_session: SessionUser, db: Database):
    user = db.get(User, auth_session.user_id)
    manages = can_manage_files(db, project, user)
    records = db.execute(
        select(ProjectFile, User.name)
        .join(User, User.id == ProjectFile.uploaded_by_id)
        .where(ProjectFile.project_id == project.id)
        .order_by(ProjectFile.uploaded_at.desc(), ProjectFile.id.desc())
    )
    return [metadata(file, name, user.id, manages) for file, name in records]


@router.post("", response_model=ProjectFileRead, status_code=status.HTTP_201_CREATED)
async def upload_file(
    request: Request, project: AccessibleProject, auth_session: SessionUser, db: Database,
    storage: Storage,
):
    # Resolve authentication and project access before accepting multipart data.
    async with request.form(max_files=1, max_fields=8, max_part_size=64 * 1024) as form:
        file = form.get("file")
        if not isinstance(file, UploadFile):
            raise HTTPException(422, "Submit one file in the multipart file field.")
        return await run_in_threadpool(store_upload, file, project, auth_session, db, storage)


def store_upload(file, project, auth_session, db, storage):
    try:
        # The multipart parser can strip legacy Windows paths before exposing filename.
        disposition = Message()
        disposition["Content-Disposition"] = file.headers.get("content-disposition", "")
        for key, value in disposition.get_params(header="content-disposition", unquote=False) or ():
            if key == "filename" and isinstance(value, str) and any(char in value for char in "/\\:"):
                raise ValueError("Invalid filename.")
        filename = checked_filename(file.filename)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    user = db.get(User, auth_session.user_id)
    try:
        key, size = storage.save(file.file)
    except UploadTooLarge as error:
        raise HTTPException(413, f"File exceeds the {storage.max_bytes}-byte upload limit.") from error
    except OSError as error:
        logger.exception("Could not save project file")
        raise storage_error() from error

    record = ProjectFile(
        project_id=project.id,
        uploaded_by_id=user.id,
        original_filename=filename,
        storage_key=key,
        size_bytes=size,
        content_type=mimetypes.guess_type(filename, strict=False)[0] or "application/octet-stream",
    )
    try:
        db.add(record)
        db.flush()
        result = metadata(record, user.name, user.id, False)
        db.commit()
    except Exception as error:
        db.rollback()
        if not commit_outcome_unknown(error):
            try:
                storage.path(key).unlink()
            except OSError:
                logger.exception("Could not clean up failed upload %s", key)
        raise
    return result


@router.get("/{file_id}/download")
def download_file(file_id: int, project: AccessibleProject, db: Database, storage: Storage):
    file = project_file(db, project, file_id, shared=True)
    try:
        source = storage.path(file.storage_key).open("rb")
    except FileNotFoundError as error:
        raise HTTPException(404, "Stored file is unavailable.") from error
    except OSError as error:
        raise storage_error() from error

    try:
        if os.fstat(source.fileno()).st_size != file.size_bytes:
            raise storage_error()
    except BaseException:
        source.close()
        raise

    def chunks():
        with source:
            while chunk := source.read(CHUNK_SIZE):
                yield chunk

    return StreamingResponse(
        chunks(),
        media_type="application/octet-stream",
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(file.original_filename, safe='')}",
            "Content-Length": str(file.size_bytes),
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
        background=BackgroundTask(source.close),
    )


@router.delete("/{file_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_file(
    file_id: int, project: AccessibleProject, auth_session: SessionUser, db: Database, storage: Storage,
):
    file = project_file(db, project, file_id)
    user = db.get(User, auth_session.user_id)
    if file.uploaded_by_id != user.id and not can_manage_files(db, project, user):
        raise HTTPException(403, "You do not have permission to remove this file.")
    original = storage.path(file.storage_key)
    pending = original.with_suffix(".deleting")
    try:
        if pending.exists():
            # A prior interrupted deletion must be reconciled before another.
            raise OSError("Pending deletion exists")
        original.rename(pending)
    except FileNotFoundError as error:
        raise HTTPException(404, "Stored file is unavailable.") from error
    except OSError as error:
        logger.exception("Could not stage removal of project file %s", file.id)
        raise storage_error() from error

    try:
        db.delete(file)
        db.commit()
    except Exception as error:
        if not commit_outcome_unknown(error):
            try:
                pending.rename(original)
            except OSError:
                logger.exception("Could not restore staged file %s", file.storage_key)
        db.rollback()
        raise

    try:
        pending.unlink()
    except OSError as error:
        logger.exception("Could not finalize deletion of project file %s", pending.name)
        raise HTTPException(503, "File removed from the project, but storage cleanup is pending.") from error
