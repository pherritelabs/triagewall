# Changelog

All notable changes to TriageWall are documented in this file.

## Unreleased

### Added

- Guided setup: `python3 scripts/setup.py` starts bundled synthetic alerts, a
  live Suricata directory, or the offline demo. It needs Python 3.9 or newer
  and no Python packages. The Docker modes check that the chosen Ollama model
  is installed, show every setting for confirmation, and keep each source in
  its own Compose project and private data directory under `.triagewall/`.
  `status`, `logs`, `stop`, and `start` manage those projects. See
  [guided setup](docs/setup.md).
- A dismissible first-investigation guide on the installed dashboard that opens
  the queue, inspects an alert, and shows its reasoning. It submits no feedback
  and can be reopened from Overview.
- A read-only [browser demo](https://demo.triagewall.io/) built from the
  dashboard with synthetic data. The same single HTML file works offline from
  `demo/index.html`, and CI checks that it stays current.

### Changed

- The guided synthetic demo shows the recorded reasoning for its bundled
  alerts, with `10.x` and `192.168.x` addresses masked. Other demo deployments
  still withhold reasoning, and IP redaction always does.
- The README leads with the browser demo and guided setup. Manual Docker setup
  remains documented as an alternative.

### Security

- Guided projects publish the dashboard on IPv4 loopback only, mount the
  Suricata directory read-only, and ignore the checkout's `.env` and Compose
  overrides.
- Docker build contexts now exclude guided-setup state, `.env.*` files,
  databases, backups, EVE logs, and private asset inventories.
- The CI dependency lock uses `certifi` 2026.10.19 to address
  [GHSA-6q48-6c7w-9gw2](https://github.com/advisories/GHSA-6q48-6c7w-9gw2).
  This affects the test workflow, not deployed services.

### Migration notes

1. Existing deployments need no database or `.env` changes. Guided setup does
   not manage or upgrade them; keep using their original Compose files.
2. Rebuild and restart the dashboard service to get the first-investigation
   guide. Alert decisions and ingest behavior are unchanged.

## [v0.4](https://github.com/pherritelabs/triagewall/releases/tag/v0.4) - 2026-08-19

### Added

- A redesigned routed analyst workbench with overview, triage queue,
  behavioural signals, integrity posture, and source-aware investigation views.
- Bounded recurrence and related-activity context, source-specific evidence,
  and queue-aware Previous/Next navigation for both Suricata and Wazuh alerts.
- A versioned operator-configuration lifecycle for prefilter policy and private
  asset inventory: immutable drafts, validation, bounded impact preview,
  explicit activation, optimistic locking, last-known-good reload, rollback,
  consumer health, and attributable audit history.
- Alert-to-configuration handoff for drafting a scoped Suricata rule or editing
  the exact inventory asset that owns an observed address.
- Queue search now accepts an exact source or destination IP address and a
  historical source or destination asset hostname, while preserving signature
  search and saved `signature` query URLs. It examines a disclosed window of
  the newest 10,000 retained alerts and has a three-second query fail-safe, so
  an absent term cannot traverse the complete retained database. Search
  cursors keep that initial candidate window stable while new alerts arrive or
  retention removes rows, and alert-detail Previous/Next navigation reuses the
  queue's opaque window identity instead of silently capturing a newer scope.
  Both ends of that window are indexable, so resuming it does not walk alerts
  that arrived later; direct searched detail links retain the window they
  capture for Previous/Next, and whitespace-only terms are treated as no
  search.
- A guided, standard-library-only API-key generator now produces an
  attributable `config:write` key and a Compose-safe hash-only `.env` entry for
  the configuration workspace.

### Changed

- The dashboard is now a multi-view application while retaining the versioned
  API and existing source-aware decision contracts.
- Both ingest consumers publish one immutable configuration bundle per decision
  and converge on durable database authority without requiring legacy mounts in
  database mode.
- Configuration previews bound row count, elapsed time, and retained-alert
  bytes; oversized or pre-metadata rows stop safely without materializing a
  rejected alert body.

### Security

- Configuration mutation remains disabled by default and requires an
  attributable API key carrying `config:write`; anonymous reads, dashboard
  feedback cookies, and demo mode cannot mutate configuration.
- Activation and rollback are explicit, acknowledgement-gated, atomic,
  generation-locked, parent-locked, and audited without storing credentials or
  configuration documents in audit details.
- Browser lifecycle ownership prevents stale loads, credentials, drafts, and
  confirmations from publishing across reload, disconnect, kind-switch, or
  replacement-draft boundaries.

### Migration notes

1. Take and verify a current backup before upgrading a persistent database.
2. Let the one-shot `migrate` and `config-bootstrap` services complete before
   dashboard or ingest services start.
3. Existing retained alerts receive no synthetic byte-size backfill. A bounded
   configuration preview stops at an older unsized row rather than reading it.
4. Configuration writes are opt-in. Run `python scripts/generate_api_key.py`,
   preserve its one-time plaintext key, add the hash-only record to `.env`, and
   set `TRIAGEWALL_CONFIG_WRITES_ENABLED=true` only when the editor is needed.
5. Queue search examines a disclosed retained window and returns an opaque
   window identity for stable pagination and investigation navigation.

## [v0.3](https://github.com/pherritelabs/triagewall/releases/tag/v0.3) - 2026-08-09

### Added

- Versioned HTTP API under `/api/v1` with Pydantic response models, OpenAPI
  `ApiKeyAuth` scheme, cursor pagination on verdicts, parameterised timeline
  (`hours`, `interval`), dedicated `/api/v1/stats`, liveness-only
  `/api/v1/health`, and Prometheus `/metrics` (stdlib text format).
- API-key authentication (`X-API-Key`) with PBKDF2-HMAC-SHA256 hashed key
  storage and scopes `read` / `feedback:write`. Writes always require a
  credential. Optional `TRIAGEWALL_API_ALLOW_UNAUTHENTICATED_READS`
  (default `true`) for read BC.
- Same-origin HttpOnly dashboard write cookie so the built-in UI can POST
  feedback without JavaScript changes.
- `TRIAGEWALL_API_REDACT_IPS` to produce deployment-keyed HMAC pseudonyms for
  non-local consumers. It defaults to `false`, so real IPs remain visible on
  trusted LAN deployments.
- `Cache-Control` / weak `ETag` / `If-None-Match` on poll-friendly reads, plus
  `generated_at` on v1 payloads.
- Operator docs: [docs/api.md](docs/api.md).
- A two-layer gold-set change-validation gate: deterministic production
  behavior fingerprints in CI and sanitized operator-side evaluation of both
  end-to-end and model-only metrics against human labels. The v0.3 baseline is
  approved from a complete 266-alert run and fails closed on guarded behavior,
  dataset, asset-inventory, invalid-output, kappa, or recall regressions.

### Changed

- Stats include canonical field `real` while retaining deprecated `real_`
  through **2026-12-31**.
- Unversioned `/api/*` routes remain as thin deprecated aliases for the
  existing dashboard (including `/api/health` storage metrics and the
  combined `/api/verdicts` shape). Removal target: **2026-12-31**.
- `/api/v1/*` payloads are validated against their declared response models at
  runtime before ETag calculation or serialization. Unknown typed filters now
  return 422, and free-form query and feedback inputs have explicit bounds.

### Fixed

- Suricata checkpoint writes are atomic. Corrupt, invalid, or unwritable
  checkpoints terminate ingest instead of silently rewinding or continuing
  with an undurable cursor.
- Suricata rotation recovery drains the checkpointed inode through a stable
  EOF, handles late appends and repeated rotation, bounds archive discovery,
  rejects partial scans and compressed successors, and fails closed whenever
  continuity cannot be proven.
- Reviewed-row retention authorization compares the exact feedback state in
  the verified backup through a bounded, cleanup-safe query.
- Gold-set evidence recomputes derived fingerprints and metrics, and the
  dataset revision now binds canonicalized alert content without emitting
  per-alert digests.
- Wazuh archive-day regressions now run portably across UTC-negative,
  UTC-positive, named-zone, and daylight-saving cases while retaining Linux
  coverage of the process-timezone path.

### Migration notes

1. Prefer `/api/v1/stats` for kiosk percentage cards; do not transfer verdict
   rows solely to read counters.
2. Prefer `/api/v1/verdicts` with `cursor` / `limit` for listing.
3. Configure `TRIAGEWALL_API_KEYS` with PBKDF2 digests from
   `triagewall.dashboard.api.auth.hash_api_key` before exposing the API beyond
   a trusted host. Set `TRIAGEWALL_API_ALLOW_UNAUTHENTICATED_READS=false` when
   keys are required for reads.
4. Set a stable `TRIAGEWALL_DASHBOARD_WRITE_SECRET` in production so dashboard
   write cookies survive process restarts.
5. Clients using `real_` should switch to `real` before 2026-12-31.
6. Enabling `TRIAGEWALL_API_REDACT_IPS=true` now requires a persistent
   `TRIAGEWALL_API_IP_HASH_SECRET` of at least 32 characters. It must differ
   from the dashboard write secret.
7. Set `TRIAGEWALL_DASHBOARD_COOKIE_SECURE=true` when the dashboard is served
   over HTTPS.
