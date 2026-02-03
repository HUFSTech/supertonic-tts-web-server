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
