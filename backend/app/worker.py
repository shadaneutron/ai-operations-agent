"""Database-backed worker.

Run once:  python -m app.worker --once
Run loop:  python -m app.worker
"""

import argparse
import time

from sqlalchemy import select

from app.agent.executor import process_run
from app.db import SessionLocal, init_db
from app.models import AgentRun


def process_next() -> bool:
    with SessionLocal() as db:
        run = db.scalar(select(AgentRun).where(AgentRun.status == "queued").order_by(AgentRun.created_at))
        if run is None:
            return False
        process_run(db, run)
        return True


def main() -> None:
    parser = argparse.ArgumentParser(description="Process queued Wasl Ops agent runs")
    parser.add_argument("--once", action="store_true", help="Process at most one queued run")
    parser.add_argument("--interval", type=float, default=2.0, help="Polling interval in seconds")
    args = parser.parse_args()

    init_db()
    if args.once:
        print("processed" if process_next() else "queue empty")
        return
    while True:
        if not process_next():
            time.sleep(args.interval)


if __name__ == "__main__":
    main()
