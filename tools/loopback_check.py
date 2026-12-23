"""Can Python make a local socket pair here? asyncio needs one before it can run anything (S2-4's recheck).

    uv run python tools/loopback_check.py            # exit 0: yes; 1: refused; 124: no answer within 10 s

It ends itself: a watchdog thread inside the process exits after ``--limit`` seconds, whatever the socket call is doing
and whoever started it (the S2d Windows review: the limit outside it did not end the run). It reads and changes no
setting, and connects to nothing but itself.
"""

from __future__ import annotations

import argparse
import os
import sys
import threading
import time


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--limit", type=float, default=10.0)
    ap.add_argument("--stall", action="store_true", help="for the test: hang as a stuck socket call would")
    args = ap.parse_args(argv)
    watchdog = threading.Timer(args.limit, lambda: os._exit(124))
    watchdog.daemon = True
    watchdog.start()
    if args.stall:
        time.sleep(3600)
    import asyncio   # noqa: PLC0415

    try:
        asyncio.run(asyncio.sleep(0))
    except OSError as exc:
        print(f"no local socket: {type(exc).__name__} {exc.errno}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
