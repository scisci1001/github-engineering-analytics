# Interrupted synchronization recovery (offline operator procedure)

Do not run this command while any application instance or synchronization worker is running or could restart. Stop all workers and prevent restarts. A RUNNING state or an old timestamp alone is not evidence that a worker has stopped. Keep MongoDB running.

Inspect `sync_states` in Compass for the repository's ObjectId, resource, status and current `run_id`. Confirm that the run was abandoned. Then run from the project root (PowerShell example; substitute actual IDs):

```powershell
uv run python -m github_analytics.infrastructure.mongodb.recover_sync --repository-id 507f1f77bcf86cd799439011 --resource pull_requests --run-id ACTUAL_RUN_ID --confirm-stopped
```

The command uses the usual project settings. The confirmation flag is an operator assertion, not an automatic liveness check. The atomic update matches repository, resource, RUNNING status and the expected run ID; it does not upsert. It sets FAILED, clears the active run ID, and records an interruption error, preserving checkpoint, last successful completion, start timestamp and persisted processed count. No imported data is deleted. A mismatched or already-finished run returns exit code 1. CLI validation errors return exit code 2.

After verifying recovery, restart the application. Once synchronization is implemented, a new run may replay from the existing checkpoint. The count is only the last persisted count, not proof of actual data writes. No synchronization endpoint, automatic takeover, lease, heartbeat, or fencing of future data writes is implemented here. Repository-wide exclusion (D-012) remains pending.

Run all tests: `uv run pytest`.
