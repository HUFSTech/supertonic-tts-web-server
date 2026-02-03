# supertonic-tts-web-server

A Text-To-Speach web server built with [**Supertonic-2 model**](https://github.com/supertone-inc/supertonic). Easy to install, use, and manage. No GPU required.

## Features

* FastAPI server with HTTP Basic Auth
* Supertonic TTS integration (auto-downloads model at startup)
* Concurrent request control via semaphore
* WAV output
* Docker-friendly entrypoint

## Requirements

* Python 3.13
  * It will likely be compatible with all versions supporting ONNX, starting from Python 3.10 and above. 
* System packages required by `onnxruntime` and audio dependencies (platform-specific)

## Quick Start with Linux Containers

Build and run using the provided `Containerfile` and `entrypoint.sh`:

```bash
docker pull docker.io/hufs24/supertonic-tts-web-server:0.0.1
docker run --rm -p 8080:80 --env-file .env supertonic-tts-web-server
```

### You can also build the image locally:

```bash
docker build -t supertonic-tts-web-server:0.0.1 -f Containerfile .
docker run --rm -p 8080:80 --env-file .env supertonic-tts-web-server
```

> [!Note]
> The container runs gunicorn on port 80 by default.

## Configuration

The server loads environment variables from `.env` at startup. Use `.env.example` as a template. You can create a `.env` file or set it as an environment variable.

* `HF_TOKEN`: HuggingFace API token (optional)
  * [The API token accelerates with the download of the model](https://huggingface.co/docs/huggingface_hub/quick-start#authentication). 

### Server and Runtime

* `WORKERS`
  * Gunicorn worker count (default: `2`)
  * Must be a non-negative integer
* `GUNICORN_EXTRA_ARGS`
  * Extra gunicorn CLI args (optional)

### Authentication

* `USERNAME`
  * HTTP Basic Auth username (default: `admin`)
* `PASSWORD`
  * HTTP Basic Auth password (default: `admin`)

### Concurrency and Performance

* `MAXIMUM_CONCURRENT_INFERENCE`
  * Max concurrent synthesis requests per worker (default: `1`)
* `SUPERTONIC_INTRA_OP_THREADS`
  * ONNX intra-op thread count (optional)
* `SUPERTONIC_INTER_OP_THREADS`
  * ONNX inter-op thread count (optional, recommended `1` if overriding)

### Resource Management

* `ACQUIRE_TIMEOUT_SECONDS`
  * Semaphore acquire timeout in seconds (default: `1.0`)
* `TEMP_DIR`
  * Directory for temporary WAV files (default: `temp`)
* `MAXIMUM_LENGTH`
  * Max input text length (default: `300` chars)

## Development

* Run tests:

```bash
pytest
```

## License

The web server license is [BSD 2-clause](LICENSE).

The Supertonic model adopts the [BigScience Open RAIL-M License](https://huggingface.co/Supertone/supertonic-2/blob/main/LICENSE).
