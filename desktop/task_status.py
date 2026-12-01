"""Shared helpers for the To Do, In Progress, and Completed task workflow."""

from datetime import datetime


TASK_STATUSES = ("To Do", "In Progress", "Completed")

STATUS_TONES = {
    "To Do": "info",
    "In Progress": "warning",
    "Completed": "success",
}

# The next step offered by the quick status button for each status.
NEXT_STATUS = {
    "To Do": ("In Progress", "Start Task"),
    "In Progress": ("Completed", "Mark Complete"),
    "Completed": ("To Do", "Reopen Task"),
}


def task_status(task):
    """Read a task's status, falling back to the completion flag."""
    status = task.get("status")
    if status in TASK_STATUSES:
        return status
    return "Completed" if task.get("is_complete") else "To Do"


def format_timestamp(value):
    """Show an API timestamp in local time, or a dash when it is not set."""
    if not value:
        return "—"
    try:
        moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return value
    if moment.tzinfo is not None:
        moment = moment.astimezone()
    return moment.strftime("%Y-%m-%d %I:%M %p")
