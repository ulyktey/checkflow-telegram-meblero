"""Background process for scheduled and reviewer-triggered Telegram polls."""

from __future__ import annotations

import asyncio
import logging
import os
import signal
from pathlib import Path

from worker.ingestion import poll_if_due
from worker.extraction import process_due_jobs
from worker.text_extraction import process_due_text_messages
from shared.job_queue import recover_expired_jobs
from starlette.concurrency import run_in_threadpool

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger("receipt_inbox_worker")
stop_event: asyncio.Event | None = None
HEARTBEAT_PATH = Path("/tmp/receipt-inbox-worker-heartbeat")


def request_shutdown() -> None:
    if stop_event is not None:
        stop_event.set()


async def run() -> None:
    global stop_event
    stop_event = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, request_shutdown)
    heartbeat_task = asyncio.create_task(_heartbeat())
    try:
        recovered = await run_in_threadpool(recover_expired_jobs)
        if recovered:
            logger.info("Recovered %d expired processing jobs", recovered)
    except Exception as exc:
        logger.error("Processing job recovery failed (%s)", type(exc).__name__)
    logger.info("Telegram ingestion worker started")
    while not stop_event.is_set():
        try:
            await poll_if_due()
            await process_due_jobs()
            await process_due_text_messages()
        except Exception as exc:
            logger.error("Worker cycle failed (%s)", type(exc).__name__)
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=5)
        except TimeoutError:
            pass
    logger.info("Worker container stopped")
    heartbeat_task.cancel()
    try:
        await heartbeat_task
    except asyncio.CancelledError:
        pass


async def _heartbeat() -> None:
    while stop_event is not None and not stop_event.is_set():
        try:
            HEARTBEAT_PATH.touch()
        except OSError as exc:
            logger.warning("Worker heartbeat could not be updated (%s)", type(exc).__name__)
        await asyncio.sleep(10)


def main() -> None:
    asyncio.run(run())


if __name__ == "__main__":
    main()
