import asyncio
import threading
import time
from pathlib import Path

import pytest
from asgi_lifespan import LifespanManager
from httpx import AsyncClient

import src.main as main


def _valid_payload(text="Hello, good morning!"):
    """
    Return a minimally valid request body for /synthesize.
    """
    return {
        "text": text,
        "voice": "F1",
        "total_steps": 15,
        "speed": 1.05,
        "max_chunk_length": None,
        "silence_duration": 0.3,
        "lang": "en",
    }


@pytest.mark.asyncio
async def test_auth_required(app_client):
    """
    Unauthenticated requests should be rejected with HTTP 401.
    """
    client, *_ = app_client
    response = await client.post("/synthesize", json=_valid_payload())
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_invalid_params_rejected(app_client):
    """
    Out-of-range or invalid parameters should be rejected with HTTP 422.
    """
    client, *_ = app_client

    bad_steps = _valid_payload()
    bad_steps["total_steps"] = 4
    response = await client.post("/synthesize", json=bad_steps, auth=("admin", "admin"))
    assert response.status_code == 422

    bad_speed = _valid_payload()
    bad_speed["speed"] = 3.0
    response = await client.post("/synthesize", json=bad_speed, auth=("admin", "admin"))
    assert response.status_code == 422

    bad_voice = _valid_payload()
    bad_voice["voice"] = "Z9"
    response = await client.post("/synthesize", json=bad_voice, auth=("admin", "admin"))
    assert response.status_code == 422

    bad_lang = _valid_payload()
    bad_lang["lang"] = "zz"
    response = await client.post("/synthesize", json=bad_lang, auth=("admin", "admin"))
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_text_length_limit(app_client):
    """
    Requests exceeding MAXIMUM_LENGTH should return HTTP 413.
    This test is a derivative of test_invalid_params_rejected.
    """
    client, *_ = app_client
    response = await client.post(
        "/synthesize",
        json=_valid_payload(text="abcdefghijklmnopqrstuvwxyzabcdefghijklmnopqrstuvwxyz"),
        auth=("admin", "admin"),
    )
    assert response.status_code == 413


@pytest.mark.asyncio
async def test_success_response_is_audio(app_client):
    """
    A valid request should return audio/wav and produce a temp file.
    """
    client, _, release_event, tmp_path = app_client
    release_event.set()

    response = await client.post("/synthesize", json=_valid_payload(), auth=("admin", "admin"))
    assert response.status_code == 200
    assert response.headers.get("content-type") == "audio/wav"
    assert any(tmp_path.iterdir())


@pytest.mark.asyncio
async def test_semaphore_limit_returns_429(app_client):
    """
    When the semaphore is exhausted, concurrent requests should return HTTP 429.
    """
    client, started_event, release_event, _ = app_client

    first_task = asyncio.create_task(
        client.post("/synthesize", json=_valid_payload(text="first"), auth=("admin", "admin"))
    )
    started = await asyncio.to_thread(started_event.wait, 1)
    assert started, "first request did not start in time"

    response = await client.post("/synthesize", json=_valid_payload(text="second"), auth=("admin", "admin"))
    assert response.status_code == 429

    release_event.set()
    first_response = await first_task
    assert first_response.status_code == 200


@pytest.mark.asyncio
async def test_semaphore_allows_two_concurrent_requests(monkeypatch, tmp_path):
    """
    When the semaphore allows 2 concurrent requests, the third should be rejected.
    """
    class CountingTTS:
        started_event = threading.Event()
        release_event = threading.Event()
        max_inflight_event = threading.Event()
        inflight_lock = threading.Lock()
        inflight = 0

        def __init__(self, auto_download=True):
            pass

        def get_voice_style(self, voice_name):
            return f"style:{voice_name}"

        def synthesize(self, **kwargs):
            with self.inflight_lock:
                self.inflight += 1
                if self.inflight == 2:
                    self.max_inflight_event.set()
            if self.release_event is not None:
                self.release_event.wait(timeout=2)
            time.sleep(0.01)
            with self.inflight_lock:
                self.inflight -= 1
            return b"wavbytes", 0.1

        def save_audio(self, wav, path):
            Path(path).write_bytes(b"RIFF....")

    monkeypatch.setenv("USERNAME", "admin")
    monkeypatch.setenv("PASSWORD", "admin")
    monkeypatch.setenv("MAXIMUM_CONCURRENT_INFERENCE", "2")
    monkeypatch.setenv("ACQUIRE_TIMEOUT_SECONDS", "0.1")
    monkeypatch.setenv("MAXIMUM_LENGTH", "50")
    monkeypatch.setenv("TEMP_DIR", str(tmp_path))

    monkeypatch.setattr(main, "TTS", CountingTTS)
    main.SupertonicVoice._cache = {}
    main.SupertonicVoice._tts = None

    async with LifespanManager(main.app):
        async with AsyncClient(app=main.app, base_url="http://test") as client:
            first_task = asyncio.create_task(
                client.post("/synthesize", json=_valid_payload(text="first"), auth=("admin", "admin"))
            )
            second_task = asyncio.create_task(
                client.post("/synthesize", json=_valid_payload(text="second"), auth=("admin", "admin"))
            )
            started = await asyncio.to_thread(CountingTTS.max_inflight_event.wait, 1)
            assert started, "second request did not start in time"

            response = await client.post(
                "/synthesize", json=_valid_payload(text="third"), auth=("admin", "admin")
            )
            assert response.status_code == 429

            CountingTTS.release_event.set()
            first_response = await first_task
            second_response = await second_task
            assert first_response.status_code == 200
            assert second_response.status_code == 200


@pytest.mark.asyncio
async def test_clean_requires_auth(app_client):
    """
    Unauthenticated clean requests should be rejected with HTTP 401.
    """
    client, *_ = app_client
    response = await client.delete("/clean")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_clean_removes_temp_files(app_client):
    """
    Clean should remove files from the temp directory and return HTTP 204.
    """
    client, _, _, tmp_path = app_client
    (tmp_path / "a.wav").write_bytes(b"test-audio")
    (tmp_path / "b.tmp").write_text("temp")

    response = await client.delete("/clean", auth=("admin", "admin"))
    assert response.status_code == 204
    assert not any(tmp_path.iterdir())


@pytest.mark.asyncio
async def test_clean_skips_directories(app_client):
    """
    Clean should not delete directories; it only removes files and symlinks.
    """
    client, _, _, tmp_path = app_client
    nested_dir = tmp_path / "nested"
    nested_dir.mkdir()
    nested_file = nested_dir / "keep.txt"
    nested_file.write_text("keep")
    (tmp_path / "root.txt").write_text("remove")

    response = await client.delete("/clean", auth=("admin", "admin"))
    assert response.status_code == 204
    assert nested_dir.exists()
    assert nested_file.exists()
    assert not (tmp_path / "root.txt").exists()


@pytest.mark.asyncio
async def test_list_files_requires_auth(app_client):
    """
    Unauthenticated list requests should be rejected with HTTP 401.
    """
    client, *_ = app_client
    response = await client.get("/files")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_list_files_returns_directory_entries(app_client):
    """
    List should return the names from the temp directory.
    """
    client, _, _, tmp_path = app_client
    (tmp_path / "one.wav").write_bytes(b"1")
    (tmp_path / "two.tmp").write_text("2")

    response = await client.get("/files", auth=("admin", "admin"))
    assert response.status_code == 200
    assert sorted(response.json()) == sorted(["one.wav", "two.tmp"])


@pytest.mark.asyncio
async def test_file_lock_returns_429_while_held(app_client):
    """
    File-management endpoints should return HTTP 429 while the shared file lock is held.
    """
    client, *_ = app_client
    await main.app.state.file_lock.acquire()

    try:
        response = await client.get("/files", auth=("admin", "admin"))
    finally:
        main.app.state.file_lock.release()

    assert response.status_code == 429
    assert response.json() == {"detail": "File system is currently busy"}


@pytest.mark.asyncio
async def test_file_lock_allows_request_if_released_before_timeout(app_client):
    """
    Waiting file-management requests should succeed if the lock is released before timeout.
    """
    client, _, _, tmp_path = app_client
    (tmp_path / "one.wav").write_bytes(b"1")

    await main.app.state.file_lock.acquire()
    request_task = asyncio.create_task(client.get("/files", auth=("admin", "admin")))

    await asyncio.sleep(0.02)
    main.app.state.file_lock.release()

    response = await request_task
    assert response.status_code == 200
    assert response.json() == ["one.wav"]


@pytest.mark.asyncio
async def test_download_file_requires_auth(app_client):
    """
    Unauthenticated download requests should be rejected with HTTP 401.
    """
    client, *_ = app_client
    response = await client.get("/file/one.wav")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_download_file_success(app_client):
    """
    Download should return the file contents and audio/wav content type.
    """
    client, _, _, tmp_path = app_client
    payload = b"RIFF....data"
    (tmp_path / "clip.wav").write_bytes(payload)

    response = await client.get("/file/clip.wav", auth=("admin", "admin"))
    assert response.status_code == 200
    assert response.headers.get("content-type") == "audio/wav"
    assert response.content == payload


@pytest.mark.asyncio
async def test_download_file_missing_returns_404(app_client):
    """
    Downloading a missing file should return HTTP 404.
    """
    client, *_ = app_client
    response = await client.get("/file/missing.wav", auth=("admin", "admin"))
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_delete_file_requires_auth(app_client):
    """
    Unauthenticated delete requests should be rejected with HTTP 401.
    """
    client, *_ = app_client
    response = await client.delete("/file/one.wav")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_delete_file_removes_target(app_client):
    """
    Delete should remove the file and return HTTP 204.
    """
    client, _, _, tmp_path = app_client
    target = tmp_path / "remove.wav"
    target.write_bytes(b"data")

    response = await client.delete("/file/remove.wav", auth=("admin", "admin"))
    assert response.status_code == 204
    assert not target.exists()


@pytest.mark.asyncio
async def test_delete_file_missing_returns_204(app_client):
    """
    Delete should be idempotent for missing files.
    """
    client, *_ = app_client
    response = await client.delete("/file/missing.wav", auth=("admin", "admin"))
    assert response.status_code == 204


@pytest.mark.asyncio
async def test_delete_file_failure_returns_500(app_client, monkeypatch):
    """
    If deletion fails, the endpoint should return HTTP 500.
    """
    client, _, _, tmp_path = app_client
    target = tmp_path / "locked.wav"
    target.write_bytes(b"data")

    def _raise_unlink(self):
        raise OSError("fail unlink")

    monkeypatch.setattr(Path, "unlink", _raise_unlink)
    response = await client.delete("/file/locked.wav", auth=("admin", "admin"))
    assert response.status_code == 500
