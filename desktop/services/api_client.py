import os
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

import httpx
from dotenv import load_dotenv


class ApiClient:
    def __init__(self):
        # Load configuration from the project root
        env_path = Path(__file__).resolve().parents[2] / ".env"
        load_dotenv(env_path)

        self.base_url = os.getenv(
            "API_BASE_URL",
            "http://127.0.0.1:8000"
        ).rstrip("/")

        # Bearer token for the signed in user. Kept in memory only.
        self.access_token = None

    def _auth_headers(self):
        if self.access_token is None:
            return {}
        return {"Authorization": f"Bearer {self.access_token}"}

    def clear_session(self):
        self.access_token = None

    def register(self, name, email, password):
        with httpx.Client(timeout=5.0) as client:
            response = client.post(
                f"{self.base_url}/auth/register",
                json={"name": name, "email": email, "password": password},
            )
            response.raise_for_status()

    def login(self, email, password):
        with httpx.Client(timeout=5.0) as client:
            response = client.post(
                f"{self.base_url}/auth/login",
                json={"email": email, "password": password}
            )
            response.raise_for_status()
            data = response.json()

        self.access_token = data["access_token"]
        return data["expires_at"]

    def get_current_user(self):
        with httpx.Client(timeout=5.0) as client:
            response = client.get(
                f"{self.base_url}/auth/me",
                headers=self._auth_headers()
            )
            response.raise_for_status()
            return response.json()

    def logout(self):
        if self.access_token is None:
            return

        try:
            with httpx.Client(timeout=5.0) as client:
                response = client.post(
                    f"{self.base_url}/auth/logout",
                    headers=self._auth_headers()
                )
                response.raise_for_status()
        finally:
            self.clear_session()

    def _check_endpoint(self, endpoint):
        try:
            with httpx.Client(timeout=3.0) as client:
                response = client.get(
                    f"{self.base_url}{endpoint}"
                )
                response.raise_for_status()

            return True

        except httpx.HTTPError as exc:
            print(
                f"Connection check failed: {exc}",
                file=sys.stderr
            )
            return False

    def check_api(self):
        return self._check_endpoint("/health")

    def check_database(self):
        return self._check_endpoint("/health/db")


    def get_projects(self):
        with httpx.Client(timeout=5.0) as client:
            response = client.get(
                f"{self.base_url}/projects",
                headers=self._auth_headers(),
            )
            response.raise_for_status()
            return response.json()

    def create_project( self, name, description, *, deadline=None, team_name=None, class_id=None ):
        if class_id is None:
            endpoint = "/projects"
        else:
            endpoint = f"/classes/{class_id}/projects"

        with httpx.Client(timeout=5.0) as client:
            response = client.post(
                f"{self.base_url}{endpoint}",
                headers=self._auth_headers(),
                json={
                    "name": name,
                    "description": description,
                    "deadline": deadline,
                    "team_name": team_name
                }
            )

            response.raise_for_status()
            return response.json()
        
    
    def get_tasks(self, project_id):
        with httpx.Client(timeout=5.0) as client:
            response = client.get(
                f"{self.base_url}/projects/{project_id}/tasks",
                headers=self._auth_headers(),
            )
            response.raise_for_status()
            return response.json()

    def create_task(self, project_id, title, *, due_date=None, assignee_id=None):
        with httpx.Client(timeout=5.0) as client:
            response = client.post(
                f"{self.base_url}/projects/{project_id}/tasks",
                headers=self._auth_headers(),
                json={
                    "title": title,
                    "due_date": due_date,
                    "assignee_id": assignee_id,
                }
            )
            response.raise_for_status()
            return response.json()

    def update_task(self, project_id, task_id, is_complete=None, *, status=None, **changes):
        payload = dict(changes)
        if is_complete is not None:
            payload["is_complete"] = is_complete
        if status is not None:
            payload["status"] = status
        with httpx.Client(timeout=5.0) as client:
            response = client.patch(
                f"{self.base_url}/projects/{project_id}/tasks/{task_id}",
                headers=self._auth_headers(),
                json=payload
            )
            response.raise_for_status()
            return response.json()

    def get_users(self):
        with httpx.Client(timeout=5.0) as client:
            response = client.get(
                f"{self.base_url}/users",
                headers=self._auth_headers(),
            )
            response.raise_for_status()
            return response.json()

    def get_team_members(self, project_id):
        with httpx.Client(timeout=5.0) as client:
            response = client.get(
                f"{self.base_url}/projects/{project_id}/members",
                headers=self._auth_headers(),
            )
            response.raise_for_status()
            return response.json()

    def add_team_member(self, project_id, user_id, project_role):
        with httpx.Client(timeout=5.0) as client:
            response = client.post(
                f"{self.base_url}/projects/{project_id}/members",
                headers=self._auth_headers(),
                json={
                    "user_id": user_id,
                    "project_role": project_role
                }
            )
            response.raise_for_status()
            return response.json()

    def remove_team_member(self, project_id, membership_id):
        with httpx.Client(timeout=5.0) as client:
            response = client.delete(
                f"{self.base_url}/projects/{project_id}/members/{membership_id}",
                headers=self._auth_headers(),
            )
            response.raise_for_status()

    def create_user(self, name, email, account_role):
        with httpx.Client(timeout=5.0) as client:
            response = client.post(
                f"{self.base_url}/users",
                headers=self._auth_headers(),
                json={
                    "name": name,
                    "email": email,
                    "account_role": account_role
                }
            )
            response.raise_for_status()
            return response.json()

    def create_class(self, course_name, crn, semester):
        with httpx.Client(timeout=5.0) as client:
            response = client.post(
                f"{self.base_url}/classes",
                headers=self._auth_headers(),
                json={
                    "course_name": course_name,
                    "crn": crn,
                    "semester": semester
                }
            )
            response.raise_for_status()
            return response.json()

    def get_classes(self):
        with httpx.Client(timeout=5.0) as client:
            response = client.get(
                f"{self.base_url}/classes",
                headers=self._auth_headers()
            )
            response.raise_for_status()
            return response.json()

    def get_class_roster(self, class_id):
        with httpx.Client(timeout=5.0) as client:
            response = client.get(
                f"{self.base_url}/classes/{class_id}/roster",
                headers=self._auth_headers()
            )
            response.raise_for_status()
            return response.json()

    def join_class(self, enrollment_code):
        with httpx.Client(timeout=5.0) as client:
            response = client.post(
                f"{self.base_url}/classes/join",
                headers=self._auth_headers(),
                json={"enrollment_code": enrollment_code},
            )

            response.raise_for_status()
            return response.json()

    def leave_class(self, class_id):
        with httpx.Client(timeout=5.0) as client:
            response = client.delete(
                f"{self.base_url}/classes/{class_id}/enrollment",
                headers=self._auth_headers(),
            )
            response.raise_for_status()

    def update_class(self, class_id, course_name, crn, semester):
        with httpx.Client(timeout=5.0) as client:
            response = client.put(
                f"{self.base_url}/classes/{class_id}",
                headers=self._auth_headers(),
                json={
                    "course_name": course_name,
                    "crn": crn,
                    "semester": semester
                }
            )

            response.raise_for_status()
            return response.json()

    def delete_class(self, class_id):
        with httpx.Client(timeout=5.0) as client:
            response = client.delete(
                f"{self.base_url}/classes/{class_id}",
                headers=self._auth_headers()
            )

            response.raise_for_status()

    def get_project_files(self, project_id):
        with httpx.Client(timeout=5.0) as client:
            response = client.get(
                f"{self.base_url}/projects/{project_id}/files", headers=self._auth_headers(),
            )
            response.raise_for_status()
            return response.json()

    def upload_project_file(self, project_id, local_path):
        path = Path(local_path)
        with path.open("rb") as source, httpx.Client(timeout=30.0) as client:
            response = client.post(
                f"{self.base_url}/projects/{project_id}/files",
                headers=self._auth_headers(),
                files={"file": (path.name, source, "application/octet-stream")},
            )
            response.raise_for_status()
            return response.json()

    def download_project_file(self, project_id, file_id, destination_path):
        destination = Path(destination_path)
        if os.path.lexists(destination):
            raise FileExistsError(destination)

        temporary = None
        try:
            with httpx.Client(timeout=30.0) as client, client.stream(
                "GET", f"{self.base_url}/projects/{project_id}/files/{file_id}/download",
                headers={**self._auth_headers(), "Accept-Encoding": "identity"},
            ) as response:
                response.raise_for_status()
                length = response.headers.get("Content-Length")
                size = 0
                with NamedTemporaryFile(prefix=".miner-download-", dir=destination.parent, delete=False) as target:
                    temporary = Path(target.name)
                    for chunk in response.iter_bytes(chunk_size=1024 * 1024):
                        size += target.write(chunk)
                if length is not None and size != int(length):
                    raise ValueError("Incomplete download.")
            # Atomically publish the complete file. A concurrently created destination is preserved.
            os.link(temporary, destination)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)

    def delete_project_file(self, project_id, file_id):
        with httpx.Client(timeout=5.0) as client:
            response = client.delete(
                f"{self.base_url}/projects/{project_id}/files/{file_id}",
                headers=self._auth_headers(),
            )
            response.raise_for_status()


    def update_project(self, project_id, **changes):
        with httpx.Client(timeout=5.0) as client:
            response = client.patch(
                f"{self.base_url}/projects/{project_id}",
                headers=self._auth_headers(),
                json=changes,
            )
            response.raise_for_status()
            return response.json()

    def delete_project(self, project_id):
        with httpx.Client(timeout=5.0) as client:
            response = client.delete(
                f"{self.base_url}/projects/{project_id}",
                headers=self._auth_headers(),
            )
            response.raise_for_status()
