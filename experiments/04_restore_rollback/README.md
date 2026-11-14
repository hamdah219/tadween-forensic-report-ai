# Experiment 04 — backup restore and image rollback

Question: can the host backup restore the database and volumes so a post-backup marker disappears, and can web/worker images roll back and forward with healthy `/health` and one generation job?

## Setup

Prerequisites: Compose stack healthy, `restic` on the host, filled `.env`, named volumes `tadween_pdf_exports` and `tadween_mlflow_artifacts`.

If restic fails writing packs under the system temp directory, set `TMPDIR` to a workspace path (for example `backup_staging/tmp`).

## Commands

```bash
# from repository root
export TMPDIR="$PWD/backup_staging/tmp"
mkdir -p "$TMPDIR"
bash experiments/04_restore_rollback/run_restore.sh
bash experiments/04_restore_rollback/run_rollback.sh
```

## Results (measured)

### Restore / RTO

| Step | Result |
|---|---|
| `scripts/backup.sh` | Snapshot `bf3e27ea` saved; wall time ≈ 3.07 s (`results/backup_run.txt`) |
| Post-backup marker | `FP-EXP04-RESTORE-MARKER` created (`True` before restore) |
| Restore scope | `pg_restore` app + mlflow; restic restore of `pdf_exports` and `mlflow_artifacts` |
| `/health` after restore | 200 |
| Marker after restore | `False` (gone) |
| **RTO** (stop web/worker → restore → healthy) | **6.981 s** (`results/rto_seconds.txt`) |

RPO for the prototype backup design remains the nightly schedule: **24 hours**.

### Rollback / roll-forward

| Step | Time s | `/health` | One generation job |
|---|---:|---|---|
| Rollback to `f7f1aae` image (`exp04-prev`) | 4.715 | 200 | completed (total 6.292 s) |
| Roll forward to `446fb6e` image (`exp04-current`) | 4.118 | 200 | completed (total 5.271 s) |

Sources: `results/rollback_seconds.txt`, `results/forward_seconds.txt`, `results/job_after_rollback.txt`, `results/job_after_forward.txt`, `results/rollback_meta.txt`.

Build of the previous image is excluded from the rollback deploy timer (build logged in `results/build_prev.txt`).
