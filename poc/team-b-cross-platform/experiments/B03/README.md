# B03 annotation sync PoC

Standalone local HTTP + SSE experiment. Python 3.11+ is required; no packages need installation.

## Run

From this directory in PowerShell:

```powershell
python server.py
```

Open http://127.0.0.1:8000/ in two browser windows. In one, connect as **alice** (read/write); in the other, connect as **bob** (read only). Create, edit and delete notes as Alice and watch Bob update. Try editing as Bob and connecting as **eve** (no access). The identities are simulated and must not be used for real authentication. Stop the server with Ctrl+C. The SQLite database `annotations.db` persists between runs. To reset demo data, stop the server and delete this file (including its `-wal` and `-shm` companions if present).

## Automated checks

```powershell
python -m unittest -v test_poc
```

Tests use a temporary database and independent port. They cover persistence on restart, idempotency, stale versions, permissions, SSE replay and create/edit/delete. They do not validate the 100/1,000-operation targets, p95 latency, real PDF rendering or cross-platform clients. Collect those measurements separately before claiming the workbook targets are met.

For an illustrative local measurement, start the server in another terminal, then run `python measure.py --count 100` (or `--count 1000`). This records raw results in `measurements.csv` and prints nearest-rank p50/p95. It measures sequential create notifications using one Python test controller and monotonic clock; it creates persistent synthetic annotations, stops at the first failure, and does not test edit/delete, UI rendering, concurrency or three platforms. This is not a complete workbook acceptance test. Stop the server and remove the demo database to reset afterwards.

## Design and limits

HTTP mutations are committed with their operation ID and ordered event in SQLite before acknowledgement. Snapshots include a cursor from the same read transaction; SSE replays events after it, including after reconnection. Events and operations are retained indefinitely for this demo. Edit/delete require the current version; a stale write is rejected. The server listens only on localhost. A single process broadcasts notifications; SQLite event replay permits recovery after restart. This is not a production deployment, distributed broadcast, real identity system, offline queue, conflict-resolution implementation, or PDF coordinate fidelity test. The page displays annotation data without rendering a PDF. Browser-only coverage does not establish desktop/mobile support.

Use synthetic data only. To change the listening port, set `B03_PORT`; to use another database file, set `B03_DB` before starting the server.
