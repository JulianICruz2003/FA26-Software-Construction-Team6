"""Summarize tasks returned by the authenticated project APIs."""

from collections import Counter
from dataclasses import dataclass
from datetime import date, timedelta

from desktop.task_status import TASK_STATUSES, task_status


@dataclass(frozen=True)
class TaskEntry:
    task: dict
    project: dict
    status: str
    due_date: date | None
    deadline: str


@dataclass(frozen=True)
class Progress:
    total: int
    completed: int
    in_progress: int
    to_do: int

    @property
    def percentage(self):
        return round(self.completed * 100 / self.total) if self.total else 0


def summarize(entries):
    counts = Counter(entry.status for entry in entries)
    return Progress(len(entries), counts["Completed"], counts["In Progress"], counts["To Do"])


def classify_deadline(due, status, today):
    if due is None:
        return "No Deadline"
    if status == "Completed":
        return "Completed"
    if due < today:
        return "Overdue"
    if due == today:
        return "Due Today"
    if due <= today + timedelta(days=6):
        return "Upcoming"
    return "Later"


def deadline_entries(entries):
    upcoming = [entry for entry in entries if entry.deadline in ("Due Today", "Upcoming")]
    overdue = [entry for entry in entries if entry.deadline == "Overdue"]

    def sort_key(entry):
        return entry.due_date, entry.project["id"], entry.task["id"]

    return sorted(upcoming, key=sort_key), sorted(overdue, key=sort_key)


def class_records(classes):
    if not isinstance(classes, list):
        raise ValueError("Expected a list of classes")
    by_id = {}
    for course in classes:
        if (
            not isinstance(course, dict) or type(course.get("id")) is not int
            or any(not isinstance(course.get(field), str) for field in ("course_name", "crn", "semester"))
        ):
            raise ValueError("Invalid class record")
        by_id.setdefault(course["id"], course)
    return list(by_id.values())


def project_records(projects):
    """Validate and deduplicate authorized project records before rendering or loading."""
    if not isinstance(projects, list):
        raise ValueError("Expected a list of projects")
    by_id = {}
    for project in projects:
        if not isinstance(project, dict) or type(project.get("id")) is not int or not isinstance(
            project.get("name"), str
        ):
            raise ValueError("Invalid project record")
        course = project.get("course")
        if course is not None and (
            not isinstance(course, dict) or not isinstance(course.get("course_name"), str)
        ):
            raise ValueError("Invalid project course")
        if any(
            project.get(field) is not None and not isinstance(project[field], str)
            for field in ("team_name", "deadline")
        ):
            raise ValueError("Invalid project metadata")
        by_id.setdefault(project["id"], project)
    return list(by_id.values())


def load_task_entries(api, projects, *, student_id=None, personal=False, today=None):
    """Load each authorized project once. Any failed response invalidates the summary."""
    if personal and type(student_id) is not int:
        raise ValueError("Missing authenticated student ID")
    today = date.today() if today is None else today
    entries = []
    seen = set()
    for project in project_records(projects):
        tasks = api.get_tasks(project["id"])
        if not isinstance(tasks, list):
            raise ValueError("Expected a list of tasks")
        for task in tasks:
            if (
                not isinstance(task, dict)
                or type(task.get("id")) is not int
                or task.get("project_id") != project["id"]
                or not isinstance(task.get("title"), str)
                or (task.get("status") not in TASK_STATUSES and not isinstance(task.get("is_complete"), bool))
                or (task.get("assignee_id") is not None and type(task["assignee_id"]) is not int)
            ):
                raise ValueError("Invalid task record")
            if personal and task.get("assignee_id") != student_id:
                continue
            key = (project["id"], task["id"])
            if key in seen:
                continue
            seen.add(key)
            due_value = task.get("due_date")
            if due_value is not None and not isinstance(due_value, str):
                raise ValueError("Invalid task deadline")
            if task.get("assignee_name") is not None and not isinstance(task["assignee_name"], str):
                raise ValueError("Invalid assignee")
            due = date.fromisoformat(due_value) if due_value is not None else None
            status = task_status(task)
            entries.append(TaskEntry(task, project, status, due, classify_deadline(due, status, today)))
    return entries
