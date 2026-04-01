#!/bin/bash
set -eu

: "${WORKERS:=2}"

case "$WORKERS" in
  ''|*[!1-9]*)
    echo "ERROR: WORKERS must be a non-negative integer (got: '$WORKERS')" >&2
    exit 1
    ;;
esac

# If the user enters another command in CMD, it will be executed as is.
# docker run image python -c '...'
if [ "${1:-}" != "" ] && [ "$1" != "gunicorn" ]; then
  exec "$@"
fi

python - <<'PY'
from supertonic import TTS
TTS(auto_download=True)
print("supertonic model prepared")
PY

# Default: run gunicorn
# You can inject your extra options to GUNICORN_EXTRA_ARGS
exec gunicorn src.main:app \
  -w "$WORKERS" \
  -k uvicorn.workers.UvicornWorker \
  -b 0.0.0.0:80 \
  ${GUNICORN_EXTRA_ARGS:-}
