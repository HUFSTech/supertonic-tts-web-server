from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from supertonic import TTS
from loguru import logger

from src.schemas import SupertonicVoice
from src.routes import essence
from src.core.logging_config import setup_logging

from contextlib import asynccontextmanager
import asyncio
import os
import json


@asynccontextmanager
async def lifespan(app: FastAPI):
    load_dotenv(dotenv_path=".env")
    setup_logging()

    app.state.credentials = {"username": os.getenv("USERNAME", "admin"), "password": os.getenv("PASSWORD", "admin")}
    app.state.temp_dir = os.getenv("TEMP_DIR", default="temp")
    os.makedirs(app.state.temp_dir, exist_ok=True)
    app.state.maximum_length = int(os.getenv("MAXIMUM_LENGTH", default=300))
    app.state.tts = TTS(auto_download=True)
    SupertonicVoice.initialize(app.state.tts)
    app.state.acquire_timeout_seconds = max(1.0, float(os.getenv("ACQUIRE_TIMEOUT_SECONDS", default=1.0)))
    app.state.sem = asyncio.Semaphore(max(1, int(os.getenv("MAXIMUM_CONCURRENT_INFERENCE", default=1))))
    app.state.file_lock = asyncio.Lock()

    app.include_router(essence)

    app.state.character_substitution = json.loads(
        os.getenv("CHARACTER_SUBSTITUTION", '{"「": "\\"", "」": "\\"", "·": ","}')
    )
    app.state.extra_features = json.loads(os.getenv("EXTRA_FEATURES", "[]"))
    for feature in app.state.extra_features:
        if str(feature).upper() == "WEB_PLAYGROUND":
            app.mount("/", StaticFiles(directory="extra_features/web_playground", html=True),
                      name="web_playground")
            logger.debug("Web Playground enabled")
    yield


app = FastAPI(
    title="Supertonic TTS Web Server",
    version="0.1.0",
    description="A text-to-speech web server built with Supertonic-2 model. Easy to install, use, and manage. No GPU required",
    lifespan=lifespan,
)

if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8000)
