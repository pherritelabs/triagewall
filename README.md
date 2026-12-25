<p align="center">
  <img src="triagewall/dashboard/static/triagewall-mark.svg" alt="TriageWall logo" width="84">
</p>

# TriageWall

**Which Suricata and Wazuh alerts need your attention?**

TriageWall groups network and host evidence in a self-hosted investigation queue.
Your rules handle familiar noise. A local Ollama model reviews the rest.
You decide what to do, and your alert data stays on your hardware.

[![Try Live Demo](docs/assets/try-live-demo.svg)](https://demo.triagewall.io/)

[Download the offline demo](https://github.com/pherritelabs/triagewall/raw/refs/heads/main/demo/index.html) · [Guided setup](#guided-setup) · [Analyze an EVE file](https://triagewall.io/tools/alert-analyzer/) · [Deploy with your sensors](docs/operations.md) · [Documentation](#documentation)

[![Release](https://img.shields.io/github/v/release/pherritelabs/triagewall?display_name=tag&sort=semver)](https://github.com/pherritelabs/triagewall/releases/latest)
[![Regression CI](https://github.com/pherritelabs/triagewall/actions/workflows/regression.yml/badge.svg)](https://github.com/pherritelabs/triagewall/actions/workflows/regression.yml)
[![CodeQL](https://github.com/pherritelabs/triagewall/actions/workflows/codeql.yml/badge.svg)](https://github.com/pherritelabs/triagewall/actions/workflows/codeql.yml)
[![License](https://img.shields.io/github/license/pherritelabs/triagewall)](LICENSE)

[![Interactive demo showing a synthetic day of alert decisions and a featured SSH investigation](docs/assets/browser-demo.png)](https://demo.triagewall.io/)

## Guided setup

From a fresh checkout, run the installer with Python 3.9 or newer. No Python packages or manual `.env` edits are needed.

```bash
git clone https://github.com/pherritelabs/triagewall.git
cd triagewall
python3 scripts/setup.py
```

| Choose | What you get | Requirements |
| --- | --- | --- |
| **1 · Synthetic alerts** | Run the full pipeline with bundled fixtures and a read-only dashboard | Local Docker Compose and a reachable Ollama model |
| **2 · Live Suricata** | Read a dedicated log directory and store decisions separately | Same as above, plus `eve.json` and your network ranges |
| **3 · Offline demo** | Explore a simulated investigation immediately | A modern browser |

For the installed modes, review the settings before startup. The installer checks
the model from Docker and opens a localhost-only dashboard. Follow **Your first
investigation** to open the queue, inspect an alert and read its reasoning.
Reopen the guide anytime from **Overview**.

[Setup and troubleshooting](docs/setup.md) · [Manual Docker setup](#run-locally-with-docker-and-ollama) · [Add Wazuh](docs/wazuh-integration.md)

Have a Suricata log already? [Analyze alert noise in your browser](https://triagewall.io/tools/alert-analyzer/) without uploading the file.

## Try an investigation

[Launch the demo](https://demo.triagewall.io/) or open the downloaded HTML file in your browser. From a checkout, open
[`demo/index.html`](demo/index.html) directly. No account, installation, GPU or internet connection is required once you have the file.

1. Select **Investigate login**. Wazuh recorded a successful SSH login after several failures.
2. Under **Related activity**, open the Suricata connection burst from the same address. Compare the two sensors’ evidence and the reasoning behind each verdict.
3. Return to **Triage queue** and search for `bastion`. Filter by sensor or switch from **Model** to **Policy** after clearing the search to inspect routine traffic.

All 4,119 events, decisions and operator reviews are synthetic. The demo runs entirely in your browser with writes disabled. [How the demo works](demo/README.md)

If this helps you evaluate TriageWall, [star the repository](https://github.com/pherritelabs/triagewall) or [tell us what you would investigate next](https://github.com/pherritelabs/triagewall/discussions).

## What runs on your network

| Step | What happens |
| --- | --- |
| Collect | Read Suricata `eve.json` and optional Wazuh `alerts.json` without changing your sensors. |
| Triage | Match scoped policy rules first. Send remaining alerts to your local model. |
| Investigate | Search by signature, exact IP or asset hostname. Inspect recurrence, related events and the original evidence. |
| Review | Record a correction or preview a rule change before explicitly activating it. TriageWall never blocks traffic. |

<details>
<summary>Watch the 20-second v0.4 walkthrough</summary>

![Overview, queue search and investigation with sanitized fixtures](docs/assets/triagewall-v04-demo.gif)

</details>

## Measured results

One homelab processed **6,000–13,000 Suricata alerts per hour**. The figures below come from deployment observations and a separate evaluation. Policy resolution measures how often the model was bypassed. It does not measure accuracy.

| Signal | Measured result | Scope |
|---|---:|---|
| Deterministic policy resolution | 99%+ typical after site tuning | Production-shaped Suricata workloads; workload-dependent |
| Source rate | 6,000–13,000 alerts/hour | Long-running homelab deployment |
| v0.3 end-to-end accuracy | 99.624% | Approved 266-alert operator evaluation |
| v0.3 end-to-end true-positive recall | 100% | Same approved evaluation |
| Local-model latency | 7–10 seconds per residual alert | Foundation-Sec-8B Q5_K_M on RTX 4060 |

The evaluation is versioned and reproducible. Read the
[gold-set methodology](docs/gold-set-gate.md), the
[v0.3 release evidence](docs/release-evidence-v0.3.md), and the
[model experiment notes](docs/experiments/). TriageWall does not present these
numbers as guarantees for every network or model.

<a id="five-minute-demo"></a>

## Run locally with Docker and Ollama

These manual steps are an alternative to guided setup. Use a separate checkout and data directory. Allow extra time
for the first model download. For a quick look at the interface, use the
[offline browser demo](#try-an-investigation).

### Requirements

- Docker Engine 20.10+ and Docker Compose v2
- Ollama on the same host or another reachable private host
- 8 GB+ GPU VRAM recommended for the default residual-alert model

```bash
git clone https://github.com/pherritelabs/triagewall.git
cd triagewall
cp .env.example .env
```

On the Ollama host, pull the default model before starting TriageWall:

```bash
ollama pull hf.co/gabriellarson/Foundation-Sec-8B-Instruct-GGUF:Q5_K_M
```

Set `DEMO_MODE=true` in `.env`. Set `OLLAMA_HOST` to an address **reachable
from the ingest container**. Its `localhost` refers to the container itself.
On Docker Desktop, a host service can usually be reached at
`http://host.docker.internal:11434`. Keep the model and dashboard on a trusted
network. Start the stack and check the service logs:

```bash
docker compose up -d
docker compose logs --tail=30 ingest dashboard
```

Open [http://localhost:8084](http://localhost:8084). Demo mode uses bundled
fixtures, masks addresses, and disables writes so you can inspect the workflow
before connecting a sensor.

Stop the fixture stack with `docker compose down`. Use a separate data directory
for real alerts. For a real deployment, set `DEMO_MODE=false` and configure the Suricata data
path, persistent data directory, Ollama host/model, and internal networks in
`.env`. The [operations guide](docs/operations.md) covers the complete setup,
database startup, storage, retention, model selection, and tuning workflow.

### Optional Wazuh connection

The opt-in `docker-compose.wazuh.yml` profile reads a same-host Wazuh manager's
`alerts.json` from a local read-only volume. It uses no Wazuh API credential and
receives no Docker socket. See the
[Wazuh integration guide](docs/wazuh-integration.md) for startup, archive
recovery, verification, and rollback.

### Configuration workspace

Configuration writes are disabled by default and require an attributable
`config:write` API key. Generate one from a private terminal:

```bash
python scripts/generate_api_key.py
```

Store the generated hash-only record in `.env`, retain the one-time plaintext
key, set `TRIAGEWALL_CONFIG_WRITES_ENABLED=true`, and restart the dashboard.
The [API authentication guide](docs/api.md#configuring-a-key) documents scopes
and deployment boundaries.

## Architecture

```mermaid
flowchart LR
    S["Suricata eve.json"] --> SA["Suricata adapter"]
    W["Wazuh alerts.json"] --> WA["Wazuh adapter"]
    SA --> P{"Scoped policy match?"}
    P -->|yes| DB["SQLite decision history"]
    P -->|no| L["Local Ollama model"]
    WA --> L
    L --> DB
    DB --> UI["Analyst workbench"]
    UI --> O["Operator review"]
    UI --> C["Versioned configuration"]
    C -. "explicit activation" .-> P
```

TriageWall Core is the supported operational product. A future TriageWall Lab
will provide isolated replay and evaluation without weakening Core's production
boundary. Read the [Core/Lab product boundary](docs/core-lab-product-boundary.md).

## Security and privacy promises

- Alert evidence and model inference stay on operator-controlled hardware.
- Sensor records are treated as untrusted input and projected through
  source-specific isolation before local-model evaluation.
- The application is read-only with respect to Suricata and Wazuh.
- Configuration mutation is default-off, API-key-only, attributable, audited,
  previewed, and explicitly activated.
- Database migration has one startup owner; consumers fail closed on incomplete
  or invalid schema/configuration state.
- Release gates cover deterministic behavior, configuration lifecycle,
  authorization, browser concurrency, checkpoints, and source-specific
  regressions.

Read [SECURITY.md](SECURITY.md) before reporting a vulnerability and
[the threat model](docs/THREAT_MODEL.md) for defended boundaries, assumptions,
and known limitations.

## Supported integrations

| Integration | Status | Notes |
|---|---|---|
| Suricata `eve.json` | Core | Durable checkpoints and fail-closed rotation recovery |
| Wazuh `alerts.json` | Optional | Local read-only volume and source-aware projection |
| Ollama | Core | Local inference; no cloud-model dependency |
| SQLite | Core | WAL-backed decision, feedback, configuration, and audit history |
| Docker Compose v2 | Supported deployment | Core-only and optional Core + Wazuh profiles |

## Documentation

- [Guided installation and first investigation](docs/setup.md)
- [Browser demo, local build and static hosting](demo/README.md)
- [Operations and deployment](docs/operations.md)
- [Wazuh integration](docs/wazuh-integration.md)
- [HTTP API and authentication](docs/api.md)
- [Operator configuration lifecycle](docs/operator-configuration-foundation.md)
- [Threat model](docs/THREAT_MODEL.md)
- [Gold-set release gate](docs/gold-set-gate.md)
- [Release evidence](docs/release-evidence-v0.4.md)
- [Model and security experiments](docs/experiments/)
- [Product roadmap](ROADMAP.md)
- [Changelog](CHANGELOG.md)

## What TriageWall does not do

- It does not block traffic or invoke active response.
- It does not replace Suricata, Wazuh, a firewall, or an endpoint agent.
- It does not make every alert correct; uncertain and false-negative outcomes
  remain possible and the operator stays in the loop.
- It does not provide cloud identity, multi-tenant authorization, or an
  internet-facing SaaS control plane.

## Community and support

Bug reports and feature requests use the repository's structured
[issue forms](https://github.com/pherritelabs/triagewall/issues/new/choose).
Use [GitHub Discussions](https://github.com/pherritelabs/triagewall/discussions)
for questions and implementation ideas. New contributors can start with issues labeled
[good first issue](https://github.com/pherritelabs/triagewall/labels/good%20first%20issue)
or [help wanted](https://github.com/pherritelabs/triagewall/labels/help%20wanted). Read [SUPPORT.md](SUPPORT.md) for the
support boundary and [CONTRIBUTING.md](CONTRIBUTING.md) before opening a pull
request.

## Support TriageWall

If TriageWall is useful to you, [GitHub Sponsors](https://github.com/sponsors/aaronphifer)
helps fund release validation, testing hardware, local-model evaluation, and
documentation. Sponsorship does not change the open-source license or replace
commercial licensing.

## License

TriageWall is licensed under [AGPL-3.0](LICENSE). Commercial licenses are
available for organizations that need to ship TriageWall without AGPL section
13 compliance; contact `licensing@triagewall.io`.

Built with [Suricata](https://suricata.io), [Wazuh](https://wazuh.com),
[Ollama](https://ollama.com), [FastAPI](https://fastapi.tiangolo.com), and the
self-hosted security community.
