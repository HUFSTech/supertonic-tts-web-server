from dotenv import load_dotenv
from fastapi import FastAPI
from supertonic import TTS

from src.schemas import SupertonicVoice
from src.routes import essence

from contextlib import asynccontextmanager
import asyncio
import os


@asynccontextmanager
async def lifespan(app: FastAPI):
    load_dotenv(dotenv_path=".env")
    app.state.credentials = {"username": os.getenv("USERNAME", "admin"), "password": os.getenv("PASSWORD", "admin")}
    app.state.temp_dir = os.getenv("TEMP_DIR", default="temp")
    os.makedirs(app.state.temp_dir, exist_ok=True)
    app.state.maximum_length = int(os.getenv("MAXIMUM_LENGTH", default=300))
    app.state.tts = TTS(auto_download=True)
    SupertonicVoice.initialize(app.state.tts)
    app.state.acquire_timeout_seconds = max(1.0, float(os.getenv("ACQUIRE_TIMEOUT_SECONDS", default=1.0)))
    app.state.sem = asyncio.Semaphore(max(1, int(os.getenv("MAXIMUM_CONCURRENT_INFERENCE", default=1))))

    app.include_router(essence)
    yield


app = FastAPI(
    title="Supertonic TTS Web Server",
    version="0.0.1",
    description="A Text-To-Speach web server built with Supertonic-2 model. Easy to install, use, and manage. No GPU required",
    lifespan=lifespan,
)


@app.get("/")
async def root():
    return {"message": "Hello World"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8000)
