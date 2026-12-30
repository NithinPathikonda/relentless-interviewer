#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat <<'EOF'
Usage: start.sh [OPTIONS] [ARGS...]

Sync the local coach environment and open the voice interview room in your browser.

Options:
  --terminal    Use agy in this terminal instead of the browser.
  --setup-voice Download the local human voice (about 3 GB, once), then exit.
  -h, --help    Show this help message and exit.

Other arguments go to "coach room" (such as --port 9000), or to agy with --terminal.
EOF
}

TERMINAL=0
SETUP_VOICE=0
ARGS=()

while (($# > 0)); do
  case "$1" in
    -h|--help)
      usage
      exit 0
      ;;
    --setup-voice)
      SETUP_VOICE=1
      shift
      ;;
    --terminal)
      TERMINAL=1
      shift
      ;;
    --)
      shift
      while (($# > 0)); do
        ARGS+=("$1")
        shift
      done
      break
      ;;
    *)
      ARGS+=("$1")
      shift
      ;;
  esac
done

SOURCE="${BASH_SOURCE[0]}"
while [[ -L "$SOURCE" ]]; do
  DIR="$(cd -- "$(dirname -- "$SOURCE")" && pwd)"
  SOURCE="$(readlink "$SOURCE")"
  [[ "$SOURCE" != /* ]] && SOURCE="$DIR/$SOURCE"
done
SCRIPT_DIR="$(cd -- "$(dirname -- "$SOURCE")" && pwd)"

missing=0
if ! command -v uv >/dev/null 2>&1; then
  printf 'Error: uv is not installed or not on PATH. Install it from https://docs.astral.sh/uv/getting-started/installation/ and try again.\n' >&2
  missing=1
fi
if ((SETUP_VOICE == 0)) && ! command -v agy >/dev/null 2>&1; then
  printf 'Error: agy is not installed or not on PATH. Install the Antigravity CLI and make sure agy is on your PATH.\n' >&2
  missing=1
fi
if ((missing != 0)); then
  exit 1
fi

cd -- "$SCRIPT_DIR"
if ((SETUP_VOICE == 1)); then
  if [[ "$(uname -s)-$(uname -m)" != "Darwin-arm64" ]]; then
    printf 'Error: the local voice needs an Apple Silicon Mac.\n' >&2
    exit 1
  fi
  uv sync --project voice --frozen
  voice/.venv/bin/python voice/worker.py --download
  printf 'The human voice is installed. Run ./start.sh and switch "Human voice" on.\n'
  exit 0
fi
uv sync --quiet

if ((TERMINAL == 1)); then
  exec agy ${ARGS[@]+"${ARGS[@]}"}
fi
exec .venv/bin/coach room ${ARGS[@]+"${ARGS[@]}"}
