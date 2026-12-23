# B04 limited PoC: test results

Run: 23 December 2026. Environment: Windows 11 Pro (build 26300), Python 3.11.9, one local server process, SQLite temporary database, localhost, synthetic annotations. The test harness reports Windows-10-10.0.26300-SP0 through Python's platform API; Windows OS inventory identified Windows 11 Pro.

## Correctness checks

`python -m unittest -v test_poc`: 2 tests passed; see `b04-test-output.txt`. The server test verifies accepting a stale edit after another writer (server-order LWW), returning the original result on an identical retry, rejecting an edit after deletion and rejecting Bob's new write after revocation. The second test verifies that the HTML and service worker resources are served; it does not test browser offline behavior.

During implementation, a manual browser smoke test created one pending annotation offline, synchronized it, then preserved another pending annotation after a server stop and page reload. This is a limited observation, not a repeatable automated browser suite. The 20-run experiment below does not test IndexedDB, service worker or client reconnection.

## Synthetic server replay experiment

Command: `python measure_replay.py`. A separate server and temporary database were used; the existing demo database was not modified. Each of 20 runs sent 100 synthetic create requests sequentially, with a fresh operation ID for each. The script verifies each response and reads the server snapshot after each run.

- 2,000/2,000 responses acknowledged with matching operation ID and text.
- 2,000/2,000 expected annotations present with matching text in the corresponding server snapshot.
- Nearest-rank p95 of 20 replay durations: **2,860 ms**. Duration is measured with Python's monotonic clock from first request to last response, excluding snapshot verification; Windows clock resolution affects granularity.
- Raw results: `b04-replay-results-runs.csv`, `b04-replay-results-operations.csv`, `b04-replay-results-summary.json`.

This is **not a measurement of SLO-11**: no real client reconnect, browser queue, local persistence, network interruption, UI, mixed operations or multiple platforms were included. It also does not prove no acknowledged operation can be lost in every failure scenario. SLO-42's full sync correctness is likewise unverified; 2,000/2,000 refers only to the server replay workload described above.

## Conclusion and remaining work

The limited evidence supports feasibility of the chosen server-order LWW behavior and sequential server-side replay locally. A fuller assessment requires repeatable end-to-end browser queue/reload/reconnect tests, interruption and lost-response scenarios, conflict and permission cases through the client, mixed operations, and the specified 20 × 100 reconnect workload. Native desktop/mobile and realistic network performance remain unverified.
