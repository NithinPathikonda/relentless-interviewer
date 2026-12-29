#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat <<'EOF'
Usage: start.sh [OPTIONS] [-- AGY_ARGS...]

Sync the local coach environment, open the camera and timer page, and start agy.

Options:
  --no-camera   Skip opening room/index.html.
  -h, --help    Show this help message and exit.

Any other arguments are passed directly to agy.
EOF
}

OPEN_CAMERA=1
AGY_ARGS=()

while (($# > 0)); do
  case "$1" in
    -h|--help)
      usage
      exit 0
      ;;
    --no-camera)
      OPEN_CAMERA=0
      shift
      ;;
    --)
      shift
      while (($# > 0)); do
        AGY_ARGS+=("$1")
        shift
      done
      break
      ;;
    *)
      AGY_ARGS+=("$1")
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
ROOM_PAGE="$SCRIPT_DIR/room/index.html"

missing=0
if ! command -v uv >/dev/null 2>&1; then
  printf 'Error: uv is not installed or not on PATH. Install it from https://docs.astral.sh/uv/getting-started/installation/ and try again.\n' >&2
  missing=1
fi
if ! command -v agy >/dev/null 2>&1; then
  printf 'Error: agy is not installed or not on PATH. Install the Antigravity CLI and make sure agy is on your PATH.\n' >&2
  missing=1
fi
if ((missing != 0)); then
  exit 1
fi

cd -- "$SCRIPT_DIR"
uv sync --quiet

if ((OPEN_CAMERA == 1)); then
  if [[ -f "$ROOM_PAGE" ]] && command -v open >/dev/null 2>&1; then
    if ! open "$ROOM_PAGE" >/dev/null 2>&1; then
      printf 'Warning: could not open camera page (%s); continuing without it.\n' "$ROOM_PAGE" >&2
    fi
  else
    printf 'Warning: could not open camera page (%s); continuing without it.\n' "$ROOM_PAGE" >&2
  fi
fi

printf 'Press F6 to talk (or type your answers).\n'
printf 'Say: "Start a strict SDE interview" or "Drill my weak spots".\n'

if ((${#AGY_ARGS[@]} > 0)); then
  exec agy "${AGY_ARGS[@]}"
else
  exec agy
fi
