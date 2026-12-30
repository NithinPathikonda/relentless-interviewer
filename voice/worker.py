"""Qwen3-TTS worker for the interview room.

Reads one JSON request per line on stdin and writes JSON events on stdout:
``ready``, then for each request any number of ``audio`` events (base64 16-bit
mono PCM) followed by ``done``. It exits as soon as stdin closes, so it can
never outlive the room, even if the room is force-killed.
"""

# Heavy libraries are imported late, so that stdin is watched while they load.
# ruff: noqa: PLC0415, ANN001

import base64
import json
import os
import queue
import sys
import threading
from array import array
from pathlib import Path

# Keep the protocol on its own copy of stdout; anything libraries print goes to stderr.
PROTOCOL = os.fdopen(os.dup(1), "w", encoding="utf-8")
os.dup2(2, 1)

MODEL = json.loads((Path(__file__).with_name("model.json")).read_text(encoding="utf-8"))
STREAMING_SECONDS = 0.32
# The model makes about 12.5 tokens a second; the cap stops a rare run-on take.
BASE_TOKENS, TOKENS_PER_WORD = 60, 10


def emit(event: str, **fields: object) -> None:
    """Send one event to the room."""
    PROTOCOL.write(json.dumps({"event": event, **fields}) + "\n")
    PROTOCOL.flush()


def read_requests(requests: queue.Queue, cancelled: set[int]) -> None:
    """Queue requests and notice cancellations; leave at once when the room is gone."""
    for line in sys.stdin:
        try:
            message = json.loads(line)
        except ValueError:
            continue
        if "cancel" in message:
            cancelled.add(message["cancel"])
        else:
            requests.put(message)
    os._exit(0)


def model_path(*, offline: bool) -> str:
    """Folder of the pinned model, downloading it only when asked to."""
    from huggingface_hub import snapshot_download

    return snapshot_download(MODEL["id"], revision=MODEL["revision"], local_files_only=offline)


def speak(model, mx, request: dict, cancelled: set[int]) -> None:
    """Stream one piece of speech."""
    text = request["text"]
    for result in model.generate(
        text=text,
        voice=request["speaker"],
        instruct=request["style"],
        lang_code="english",
        max_tokens=BASE_TOKENS + TOKENS_PER_WORD * len(text.split()),
        stream=True,
        streaming_interval=STREAMING_SECONDS,
    ):
        if request["id"] in cancelled:
            break
        samples = result.audio.tolist()
        if samples:
            pcm = array("h", (int(max(-1.0, min(1.0, x)) * 32767) for x in samples))
            emit("audio", id=request["id"], pcm=base64.b64encode(pcm.tobytes()).decode())


def memory_gb(mx) -> float:
    """Memory the model holds, including the GPU memory MLX keeps."""
    return round((mx.get_active_memory() + mx.get_cache_memory()) / 1e9, 1)


def main() -> None:
    """Load the model, then answer requests until stdin closes."""
    if "--download" in sys.argv:
        print(model_path(offline=False), file=sys.stderr)
        return
    requests: queue.Queue = queue.Queue()
    cancelled: set[int] = set()
    threading.Thread(target=read_requests, args=(requests, cancelled), daemon=True).start()

    import mlx.core as mx
    from mlx_audio.tts.utils import load_model

    model = load_model(model_path(offline=True))
    # The first generation is much slower than the rest, so do it before saying ready.
    for _ in model.generate(text="Hello.", voice="Aiden", lang_code="english", max_tokens=40):
        pass
    mx.clear_cache()
    emit("ready", memory_gb=memory_gb(mx))

    while True:
        request = requests.get()
        if request["id"] in cancelled:
            continue
        try:
            speak(model, mx, request, cancelled)
        except Exception as exc:  # one bad request must not take the voice down
            emit("error", id=request["id"], message=str(exc)[:200])
        else:
            mx.clear_cache()
            emit("done", id=request["id"], memory_gb=memory_gb(mx))


if __name__ == "__main__":
    main()
