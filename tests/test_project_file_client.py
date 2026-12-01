from types import SimpleNamespace

import httpx
import pytest

from desktop.services import api_client
from server.file_storage import checked_filename


@pytest.fixture
def make_client(monkeypatch):
    def create(respond):
        transport = httpx.MockTransport(respond)
        monkeypatch.setattr(
            api_client, "httpx",
            SimpleNamespace(Client=lambda **kwargs: httpx.Client(transport=transport, **kwargs)),
        )
        monkeypatch.setenv("API_BASE_URL", "https://api.example.com")
        client = api_client.ApiClient()
        client.access_token = "test-session"
        return client

    return create


def test_authenticated_file_requests_transmit_bytes(make_client, tmp_path):
    source = tmp_path / "Résumé notes.txt"
    content = b"\x00\xff\r\noriginal bytes"
    source.write_bytes(content)
    requests = []

    def respond(request):
        requests.append((request.method, request.url.path))
        assert request.headers["Authorization"] == "Bearer test-session"
        if request.method == "POST":
            assert request.headers["Content-Type"].startswith("multipart/form-data;")
            assert b'name="file"' in request.content
            assert source.name.encode() in request.content
            assert content in request.content
            assert str(tmp_path).encode() not in request.content
            return httpx.Response(201, json={"id": 8})
        if request.method == "DELETE":
            return httpx.Response(204)
        if request.url.path.endswith("/download"):
            return httpx.Response(200, content=content)
        return httpx.Response(200, json=[{"id": 8}])

    client = make_client(respond)
    assert client.upload_project_file(3, source) == {"id": 8}
    assert client.get_project_files(3) == [{"id": 8}]
    destination = tmp_path / "copy.txt"
    client.download_project_file(3, 8, destination)
    assert destination.read_bytes() == content
    assert not list(tmp_path.glob(".miner-download-*"))
    client.delete_project_file(3, 8)
    assert requests == [
        ("POST", "/projects/3/files"), ("GET", "/projects/3/files"),
        ("GET", "/projects/3/files/8/download"), ("DELETE", "/projects/3/files/8"),
    ]


@pytest.mark.parametrize("mode", ["truncated", "existing", "raced", "interrupted"])
def test_download_failure_preserves_destination_without_partials(make_client, tmp_path, mode):
    destination = tmp_path / "copy.txt"

    class Interrupted(httpx.SyncByteStream):
        def __iter__(self):
            yield b"partial"
            raise httpx.ReadError("connection lost")

    def respond(request):
        if mode == "existing":
            pytest.fail("An existing destination must be detected before a request")
        if mode == "raced":
            destination.write_bytes(b"keep")
        if mode == "interrupted":
            return httpx.Response(200, stream=Interrupted())
        headers = {"Content-Length": "12"} if mode == "truncated" else {}
        return httpx.Response(200, headers=headers, content=b"short")

    client = make_client(respond)
    if mode == "existing":
        destination.write_bytes(b"keep")
    with pytest.raises((ValueError, FileExistsError, httpx.ReadError)):
        client.download_project_file(3, 8, destination)
    if mode in ("existing", "raced"):
        assert destination.read_bytes() == b"keep"
    else:
        assert not destination.exists()
    assert not list(tmp_path.glob(".miner-download-*"))


@pytest.mark.parametrize("name", ["notes\n.txt", "notes\x7f.txt", "notes\u202e.txt", "bad.", " "])
def test_filename_validation_rejects_invalid_display_names(name):
    with pytest.raises(ValueError):
        checked_filename(name)
