"""python -m notes [PORT] [DATABASE]: serve the API."""

import signal
import sys

from notes.api import serve
from notes.store import Store


def main(argv: list[str]) -> int:
    # Ctrl-C stops the server where the process that started it ignores the signal too, as a shell's
    # background job does: Python then leaves it ignored unless it is told otherwise.
    _ = signal.signal(signal.SIGINT, signal.default_int_handler)
    port = int(argv[1]) if len(argv) > 1 else 8000
    server = serve(Store(argv[2] if len(argv) > 2 else "notes.db"), port)
    print(f"notes on http://127.0.0.1:{server.server_address[1]}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
