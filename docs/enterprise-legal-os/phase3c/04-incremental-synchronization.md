# Durable incremental synchronization

The worker takes a connector lock. Initial discovery takes a start token before recursive listing. Each change-page transaction closes affected visibility, stages external IDs idempotently and advances its cursor. Pending work can resume after interruption. Metadata is reread on each processing attempt. Uncertain folder signals and expired cursors quarantine the connector corpus before a controlled scan. Drive events describe current state, which is why the worker rereads the file and ancestry instead of treating events as a complete revision history.

Content capture, pages, chunk insertion, permission replacement and queue removal commit together. Failed discovery leaves earlier content unavailable. Per-file retry work is capped at three attempts. Steady-state scheduling remains an operator responsibility. [Worker](../../../knowledge/worker.py) · [Sync transactions](../../../knowledge/sync.py)
