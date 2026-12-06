"""Process leased operations using a separate restricted worker login."""

import argparse
import logging
import os
import signal
from threading import Event, Thread
from uuid import UUID

from .database import Database, StoreUnavailable


logger = logging.getLogger(__name__)


def run_one(store):
    with store.transaction() as conn:
        job = conn.execute("select * from legal_brain.claim_job()").fetchone()
    if job is None:
        with store.transaction() as conn:
            clm = conn.execute("""select case when to_regprocedure('legal_brain.clm_deliver_reminder()') is null
              then false else has_function_privilege(current_user,'legal_brain.clm_deliver_reminder()','EXECUTE') end as ok""").fetchone()["ok"]
            if clm:
                outcome = conn.execute("select legal_brain.clm_deliver_reminder() as outcome").fetchone()["outcome"]
                if outcome != "idle":
                    return outcome
        with store.transaction() as conn:
            litigation = conn.execute("""select case when to_regprocedure('legal_brain.lit_deliver_reminder()') is null
              then false else has_function_privilege(current_user,'legal_brain.lit_deliver_reminder()','EXECUTE') end as ok""").fetchone()["ok"]
            if litigation:
                outcome = conn.execute("select legal_brain.lit_deliver_reminder() as outcome").fetchone()["outcome"]
                if outcome != "idle":
                    return outcome
        with store.transaction() as conn:
            mail_enabled = conn.execute("""select case when to_regprocedure('legal_brain.mail_simulate_outbound()') is null
              then false else has_function_privilege(current_user,'legal_brain.mail_simulate_outbound()','EXECUTE') end as ok""").fetchone()["ok"]
            if mail_enabled:
                outcome=conn.execute("select legal_brain.mail_simulate_outbound() as outcome").fetchone()["outcome"]
                if outcome!="idle":
                    return outcome
        with store.transaction() as conn:
            governance=conn.execute("""select case when to_regprocedure('legal_brain.corp_deliver_reminder()') is null
              then false else has_function_privilege(current_user,'legal_brain.corp_deliver_reminder()','EXECUTE') end as ok""").fetchone()["ok"]
            if governance:
                outcome = conn.execute("select legal_brain.corp_deliver_reminder() as outcome").fetchone()["outcome"]
                if outcome != "idle":
                    return outcome
        with store.transaction() as conn:
            available = conn.execute("""select coalesce(has_function_privilege(
                current_user,to_regprocedure('legal_brain.corpus_run_one()'),'EXECUTE'),false) as ok""").fetchone()["ok"]
            if available:
                outcome=conn.execute("select legal_brain.corpus_run_one() as outcome").fetchone()["outcome"]
                if outcome!="idle":
                    return outcome
        with store.transaction() as conn:
            available=conn.execute("""select coalesce(has_function_privilege(
                current_user,to_regprocedure('legal_brain.ops_deliver_reminder()'),'EXECUTE'),false) as ok""").fetchone()["ok"]
            return conn.execute("select legal_brain.ops_deliver_reminder() as outcome").fetchone()["outcome"] if available else "idle"
    with store.transaction() as conn:
        return conn.execute("select legal_brain.complete_job(%s,%s) as outcome",
                            (job["job_id"], job["lease_id"])).fetchone()["outcome"]


def serve_drive(stopping, connector):
    from knowledge.drive_hosted import run_hosted
    from knowledge.provider import ProviderError

    while not stopping.is_set():
        try:
            result = run_hosted(connector)
            logger.info("Drive sync %s, processed %s", result["status"], result["processed"])
        except ProviderError as exc:
            logger.warning("Drive sync unavailable (%s)", exc.reason)
        except Exception as exc:
            logger.warning("Drive sync failed (%s)", type(exc).__name__)
        stopping.wait(60)


def serve(store):
    """Poll serially. PostgreSQL leases protect jobs across worker restarts."""
    stopping = Event()

    def stop(_signal, _frame):
        stopping.set()

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    drive_id = os.environ.get("LEGAL_BRAIN_DRIVE_CONNECTOR_ID")
    if drive_id:
        Thread(target=serve_drive, args=(stopping, UUID(drive_id)), daemon=True).start()
    logger.info("Worker started")
    retry_delay = 2
    while not stopping.is_set():
        try:
            outcome = run_one(store)
        except StoreUnavailable:
            logger.warning("Worker database unavailable. Retrying in %s seconds.", retry_delay)
            stopping.wait(retry_delay)
            retry_delay = min(retry_delay * 2, 30)
            continue
        retry_delay = 2
        if outcome == "idle":
            stopping.wait(5)
        else:
            logger.info("Worker operation outcome %s", outcome)
    logger.info("Worker stopped")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--serve", action="store_true", help="Poll continuously for hosted jobs")
    args = parser.parse_args()
    store = Database(os.environ["LEGAL_BRAIN_WORKER_DATABASE_URL"], worker=True)
    if args.serve:
        logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
        try:
            serve(store)
        except Exception as exc:
            logger.error("Worker stopped after an unexpected %s", type(exc).__name__)
            return 1
    else:
        print(run_one(store))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
