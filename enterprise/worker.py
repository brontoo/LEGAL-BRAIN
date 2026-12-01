"""Run one leased integrity job using a separate restricted worker login."""

import os

from .database import Database


def run_one(store):
    with store.transaction() as conn:
        job = conn.execute("select * from legal_brain.claim_job()").fetchone()
    if job is None:
        return "idle"
    with store.transaction() as conn:
        return conn.execute("select legal_brain.complete_job(%s,%s) as outcome",
                            (job["job_id"], job["lease_id"])).fetchone()["outcome"]


if __name__ == "__main__":
    print(run_one(Database(os.environ["LEGAL_BRAIN_WORKER_DATABASE_URL"], worker=True)))
