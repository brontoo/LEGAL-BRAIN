"""Run one leased integrity job using a separate restricted worker login."""

import os

from .database import Database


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
            return conn.execute("select legal_brain.corp_deliver_reminder() as outcome").fetchone()["outcome"] if governance else "idle"
    with store.transaction() as conn:
        return conn.execute("select legal_brain.complete_job(%s,%s) as outcome",
                            (job["job_id"], job["lease_id"])).fetchone()["outcome"]


if __name__ == "__main__":
    print(run_one(Database(os.environ["LEGAL_BRAIN_WORKER_DATABASE_URL"], worker=True)))
