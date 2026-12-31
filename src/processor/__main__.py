"""Entry point for the processor service."""

from __future__ import annotations

import logging
import os
import signal
import sys
import time
from datetime import UTC, datetime

from processor.config import Config
from processor.db import Job, check_connection, make_session
from processor.pipeline import process_observation

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(name)s %(levelname)s %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%S",
)
log = logging.getLogger("processor")

_shutdown = False


def _handle_signal(signum: int, frame: object) -> None:
    global _shutdown
    log.info("Received signal %d, shutting down gracefully", signum)
    _shutdown = True


def _claim_next_job(session: object, worker_id: str) -> Job | None:
    """Atomically claim the next process job."""
    result = session.execute(  # type: ignore[union-attr]
        Job.__table__.select()
        .where(Job.job_type == "process")
        .where(Job.status == "queued")
        .order_by(Job.priority.desc(), Job.created_at.asc())
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    row = result.first()
    if row is None:
        return None

    job = session.get(Job, row.id)  # type: ignore[union-attr]
    if job is None:
        return None

    job.status = "processing"
    job.worker_id = worker_id
    job.started_at = datetime.now(UTC)
    job.attempts += 1
    session.commit()  # type: ignore[union-attr]
    return job


def main() -> None:
    signal.signal(signal.SIGTERM, _handle_signal)
    signal.signal(signal.SIGINT, _handle_signal)

    config = Config()
    worker_id = f"processor-{os.getpid()}"
    poll_interval = int(os.environ.get("POLL_INTERVAL", "30"))

    log.info("RomanEcho Processor starting (worker=%s)", worker_id)

    if not check_connection(config):
        log.error("Cannot connect to database, exiting")
        sys.exit(1)

    Session = make_session(config)
    log.info("Connected to database")

    while not _shutdown:
        processed = 0
        try:
            with Session() as session:
                while not _shutdown:
                    job = _claim_next_job(session, worker_id)
                    if job is None:
                        break
                    try:
                        count = process_observation(session, config, job)
                        job.status = "completed"
                        job.completed_at = datetime.now(UTC)
                        session.commit()
                        processed += 1
                        log.info("Job %d done: %d sources", job.id, count)
                    except Exception:
                        log.exception("Processing failed for job %d", job.id)
                        import traceback

                        job.error_message = traceback.format_exc()[-500:]
                        if job.attempts >= job.max_attempts:
                            job.status = "failed"
                        else:
                            job.status = "queued"
                        session.commit()
        except Exception:
            log.exception("Cycle failed")

        if processed == 0 and not _shutdown:
            log.debug("No jobs, sleeping %ds", poll_interval)
            for _ in range(poll_interval):
                if _shutdown:
                    break
                time.sleep(1)

    log.info("Processor shut down cleanly")


if __name__ == "__main__":
    main()
