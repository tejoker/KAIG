"""
Run the Atlas backend and Vite frontend together for local development.

This avoids the common mistake of starting the backend, stopping it with Ctrl+C,
and then running only the frontend.
"""

from __future__ import annotations

import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    commands = [
        [sys.executable, "scripts/atlas.py", "serve", "--host", "127.0.0.1", "--port", "8765"],
        ["npm", "run", "dev", "--prefix", "frontend"],
    ]
    processes = [
        subprocess.Popen(command, cwd=ROOT)  # noqa: S603 - fixed local dev commands
        for command in commands
    ]

    def stop_all() -> None:
        for process in processes:
            if process.poll() is None:
                process.terminate()
        for process in processes:
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()

    def handle_signal(signum: int, _frame: object) -> None:
        print(f"\nStopping dev services after signal {signum}...")
        stop_all()
        raise SystemExit(0)

    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)

    print("Atlas backend: http://127.0.0.1:8765")
    print("Frontend:      http://127.0.0.1:5173")
    print("Stop both with Ctrl+C.")

    try:
        while True:
            for process in processes:
                code = process.poll()
                if code is not None:
                    stop_all()
                    return code
            time.sleep(0.5)
    finally:
        stop_all()


if __name__ == "__main__":
    raise SystemExit(main())
