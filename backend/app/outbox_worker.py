"""Run the Kafka outbox relay independently of the FastAPI request workers."""

from __future__ import annotations

import logging
import signal
from pathlib import Path
from threading import Event

from dotenv import load_dotenv


def main() -> None:
    load_dotenv(Path(__file__).resolve().parents[2] / ".env")
    from .db import SessionLocal
    from .events import event_streamer

    logging.basicConfig(level=logging.INFO)
    log = logging.getLogger("tripsync.outbox")
    if not event_streamer.distributed:
        raise SystemExit("KAFKA_BOOTSTRAP_SERVERS is required for the standalone outbox worker.")

    stop = Event()

    def request_stop(_signal, _frame):
        stop.set()

    for termination in (signal.SIGINT, signal.SIGTERM):
        signal.signal(termination, request_stop)
    log.info("Kafka outbox worker started.")
    while not stop.is_set():
        try:
            with SessionLocal() as db:
                dispatched = event_streamer.flush_outbox(db)
            if dispatched:
                log.info("Published %d acknowledged outbox events.", len(dispatched))
            if len(dispatched) < 50:
                stop.wait(1)
        except Exception as exc:
            log.error("Outbox cycle failed; will retry error_type=%s", type(exc).__name__)
            stop.wait(3)


if __name__ == "__main__":
    main()
