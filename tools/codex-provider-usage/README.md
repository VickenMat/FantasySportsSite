# Codex provider usage adapter

This independent Python package reads provider usage through the installed Codex app-server and returns a small JSON observation. It has no Fantasy Evolution imports or writes. It does not start a thread or model turn, log in, redeem a reset credit, buy credits, or change a scheduler.

## CLI

From this directory, install locally with `python3 -m pip install .`, then run:

```sh
codex-provider-usage
codex-provider-usage --codex /opt/homebrew/bin/codex --timeout 10 --attempts 1
```

Without installation, from the repository root:

```sh
PYTHONPATH=tools/codex-provider-usage/src python3 -m codex_provider_usage
```

The CLI prints one sanitized JSON object. Exit code `0` means a fresh observation; `2` means the provider was unavailable or the observation was invalid. `--timeout` is bounded to 0.2–30 seconds per attempt and `--attempts` to 1–3. Standard error from Codex is discarded; provider errors are classified rather than returned verbatim.

## Python interface

```python
from codex_provider_usage import ProviderUsageAdapter

usage = ProviderUsageAdapter(cache_ttl_seconds=60, timeout_seconds=8, max_attempts=2)
snapshot = usage.read()             # cached for up to 60 seconds
fresh = usage.read(force=True)      # force a new provider observation
if fresh["available"] and not fresh["observation"]["stale"]:
    print(fresh["primary"]["remainingPercent"])
```

Keep one adapter instance per long-lived process for the in-memory cache. No cache or response is written to disk. A failed refresh returns the last observation marked `stale: true` and `available: false`; without a previous observation the usage fields are null. Consumers should treat `available` as metadata only: they must still enforce their own admission, owner authorization, cost, concurrency, and local launch budgets.

The adapter starts `codex app-server --listen stdio://`, sends `initialize`, waits for its response, then sends `initialized` and `account/rateLimits/read`. It uses Codex's existing managed authentication without reading credential files or passing API keys. It accepts only `ordinaryUsageAllowed`, primary and optional secondary windows, additional named limit windows, sanitized credit availability, spend control, rate-limit type, and the count of available free resets. It drops account IDs, installation IDs, reset-credit identifiers, plan labels, and all unknown fields. It never uses the free-reset count to trigger an action. `remainingPercent` is `100 - usedPercent`, not a remaining token quantity. Timestamp values are UTC. Observations include their collection time, age, cache state, and source.

Transport output is capped at 1 MiB. Each process has a deadline, graceful termination, and forced cleanup if it does not exit. Transient failures receive at most the configured bounded retries; authentication and explicit provider errors do not retry.

## Integration guidance

Fantasy Evolution's Control Center uses this package for an authenticated, read-only Overview panel with a five-minute in-memory refresh. It does not feed task admission or the scheduler. For multiple projects, run this adapter once in a trusted local coordinator and share only its sanitized fresh snapshot. Label age in every UI and treat missing or stale observations as unavailable. A future coordinator must add an independent atomic cross-project reservation ledger and retain every project's existing authorization, scheduler, and local launch safeguards. Do not connect provider readings to Fantasy Evolution's active queue or scheduler without a separately reviewed change.

Two consecutive live metadata reads on Codex CLI 0.172.0 reported the same 52% weekly consumption; a third cached read made no provider call. The protocol contains no model-turn request. Because the provider rounds its displayed percentage, these observations establish no **visible** allowance increase, rather than proving that an unreported fractional change is impossible.

## Tests

```sh
PYTHONPATH=tools/codex-provider-usage/src python3 -W error -m unittest discover -s tools/codex-provider-usage/tests -v
```
