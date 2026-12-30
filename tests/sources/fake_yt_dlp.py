"""Sustituto de yt-dlp para los tests: se comporta según su primer argumento."""

import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

mode, record, *arguments = sys.argv[1:]
Path(record).write_text(json.dumps({"arguments": arguments, "environment": dict(os.environ)}))


def output_file() -> Path:
    return Path(arguments[arguments.index("--output") + 1].replace("%(ext)s", "m4a"))


if mode == "info":
    print(json.dumps({"id": 123, "title": "Sesión", "uploader": "Canal", "duration": 3600.5,
                      "thumbnail": "https://i/1.jpg", "filesize_approx": 1000, "description": "A - B"}))
elif mode == "live":
    print(json.dumps({"id": "1", "title": "Directo", "duration": None, "live_status": "is_live"}))
elif mode == "garbage":
    print("null")
elif mode == "error":
    print("WARNING: [soundcloud] only available for registered users", file=sys.stderr)
    print("ERROR: [youtube] a: Private video. Sign in if you've been granted access", file=sys.stderr)
    sys.exit(1)
elif mode == "download":
    print("ruido", "x" * 200_000, file=sys.stderr)   # más de lo que cabe en la tubería
    for done in (0, 50, 100):
        print(json.dumps({"downloaded_bytes": done, "total_bytes": None, "total_bytes_estimate": 100}), flush=True)
    print("línea que no es progreso", flush=True)
    output_file().write_bytes(b"audio")
elif mode == "fragments":
    # El tamaño estimado crece con cada trozo
    for index, estimate in ((0, 10), (1, 40), (1, 90), (2, 100), (4, 100)):
        print(json.dumps({"downloaded_bytes": index * 10, "total_bytes_estimate": estimate,
                          "fragment_index": index, "fragment_count": 4}), flush=True)
    output_file().write_bytes(b"audio")
elif mode == "no-file":
    pass
elif mode in ("hang", "stubborn"):
    if mode == "stubborn":
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
    child = subprocess.Popen(["sleep", "60"])
    Path(record).write_text(json.dumps([os.getpid(), child.pid]))
    print(json.dumps({"downloaded_bytes": 1, "total_bytes": 100}), flush=True)
    time.sleep(60)
