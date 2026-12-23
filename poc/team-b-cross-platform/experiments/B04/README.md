# B04 offline annotation PoC

Standalone browser-only offline queue and server-order last-write-wins experiment. Python 3.11+; no third-party packages. B03 is unchanged.

## Start

```powershell
cd poc/team-b-cross-platform/experiments/B04
python server.py
```

Open http://127.0.0.1:8001/ in two browser tabs. Select Alice in one; select Bob and click **Open client** in the other. Each identity has a separate IndexedDB database in the same browser profile; use only one active tab per identity. Click **Refresh server state** to see the other client's updates. Wait for **Offline shell ready** before testing a server outage. Use synthetic data only.

## Try offline sync

1. In Alice, check **Simulate offline**, add a note. It appears as pending.
2. Uncheck the box; the queue replays. The operation should become synced.
3. In Bob, click **Refresh server state** to see the result.

To test a real outage, queue a note with simulated offline checked, stop the server with Ctrl+C, then reload the page. The cached shell and pending note should appear. Restart the server and click **Sync pending**. The application must be opened online once before an offline reload works. The simulated offline checkbox resets on reload; a failed network request leaves the operation pending.

## Try LWW

1. Alice creates a note online. In Bob, click **Refresh server state** so both see it.
2. In Alice, check **Simulate offline** and edit the note to `Alice offline`.
3. In Bob, edit the same note to `Bob online` while connected.
4. In Alice, uncheck **Simulate offline**. Alice's edit arrives last and wins, even though it was made earlier. The queue reports a stale overwrite. Refresh Bob to see it.

For delete-wins: queue an Alice edit offline, delete the same note as Bob, then reconnect Alice. Her edit is rejected; it does not recreate the annotation. For permission revocation: queue Bob's edit offline, click **Revoke** in Alice's online tab, then reconnect Bob. His edit is rejected. Click **Grant** to restore test permission. Rejected and blocked queue entries are retained for inspection; this limited demo has no retry/discard UI for permanently rejected entries.

## Automated server checks

```powershell
python -m unittest -v test_poc
```

These check server-order stale edits, duplicate retry, delete-wins, simulated revoked write permission and that shell resources are served. They do not automate browser IndexedDB, service-worker behavior, the 20 × 100 workload, or p95 latency.

`python measure_replay.py` runs an isolated synthetic server-side benchmark (20 runs of 100 sequential create requests by default), records per-operation and per-run CSVs, and checks server snapshots. It does not exercise a browser queue or measure actual reconnect time. See `RESULTS.md` for the observed run and its limits.

## Boundaries

Queue and local snapshot are stored together in an IndexedDB transaction. Requests are frozen before the first send; the server persists the operation ID and result with the change. The server rejects edits after delete and rejects writes when Bob's test permission is revoked. This is a localhost experiment, not real authentication, security, a production sync engine, a PDF reader, native desktop/mobile support, multi-tab coordination for the same identity, or a durability guarantee against browser eviction. It uses manual refresh, not live SSE subscription. The 20 × 100 reconnect benchmark and formal acceptance evidence have not been implemented or run. The test-only permission endpoint is intentionally unprotected and must never be deployed as-is.

Server data lives in `annotations.db` and is separate from B03. Browser storage is separate from the server database. For a clean test, stop the server and remove the B04 database files; separately clear site data for `http://127.0.0.1:8001` in the browser if you also want to remove its local queues and cached shell.
