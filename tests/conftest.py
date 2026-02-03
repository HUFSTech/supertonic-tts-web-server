"""Test fixtures and test doubles for FastAPI integration tests."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
  sys.path.insert(0, str(ROOT))
import threading
import time
from pathlib import Path

import pytest
import pytest_asyncio
from asgi_lifespan import LifespanManager
from httpx import AsyncClient

import src.main as main


class DummyTTS:
    """
    Test double for the Supertonic TTS class used by main.TTS.

    Behavior:
    - skips model loading in __init__
    - returns deterministic style ids from get_voice_style
    - optionally blocks in synthesize until release_event is set
    - raises for sentinel text "__raise__" to simulate synthesis failures
    - writes a minimal WAV header on save_audio
    """
    started_event: threading.Event | None = None
    release_event: threading.Event | None = None

    def __init__(self, auto_download=True):
        # Ignore real model loading in tests.
        pass

    def get_voice_style(self, voice_name):
        return f"style:{voice_name}"

    def synthesize(self, **kwargs):
        """Simulate synthesis and optional blocking for concurrency tests."""
        if self.started_event is not None:
            self.started_event.set()
        if kwargs.get("text") == "__raise__":
            raise RuntimeError("forced failure for test")
        if self.release_event is not None:
            self.release_event.wait(timeout=2)
        time.sleep(0.01)
        return b"wavbytes", 0.1

    def save_audio(self, wav, path):
        """Persist a tiny WAV-like file so FileResponse can read it."""
        Path(path).write_bytes(b"RIFF....")


@pytest_asyncio.fixture
async def app_client(monkeypatch, tmp_path):
    """
    Async test client wired to the app with deterministic test settings.

    Provides:
    - AsyncClient bound to the FastAPI app under LifespanManager
    - started_event: set when DummyTTS.synthesize begins
    - release_event: gate to unblock DummyTTS.synthesize (for semaphore tests)
    - tmp_path: per-test temp dir for generated audio files

    Environment is configured for tests:
    - Basic auth creds: admin/admin
    - MAXIMUM_CONCURRENT_INFERENCE=1, ACQUIRE_TIMEOUT_SECONDS=0.1
    - MAXIMUM_LENGTH=50 to exercise length checks easily
    - TEMP_DIR points to tmp_path for isolated artifacts
    """
    started_event = threading.Event()
    release_event = threading.Event()
    DummyTTS.started_event = started_event
    DummyTTS.release_event = release_event

    monkeypatch.setenv("USERNAME", "admin")
    monkeypatch.setenv("PASSWORD", "admin")
    monkeypatch.setenv("MAXIMUM_CONCURRENT_INFERENCE", "1")
    monkeypatch.setenv("ACQUIRE_TIMEOUT_SECONDS", "0.1")
    monkeypatch.setenv("MAXIMUM_LENGTH", "50")
    monkeypatch.setenv("TEMP_DIR", str(tmp_path))

    monkeypatch.setattr(main, "TTS", DummyTTS)
    main.SupertonicVoice._cache = {}
    main.SupertonicVoice._tts = None

    async with LifespanManager(main.app):
        async with AsyncClient(app=main.app, base_url="http://test") as client:
            yield client, started_event, release_event, tmp_path
