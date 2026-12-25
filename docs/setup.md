# Guided local setup

From the repository root, run this with Python 3.9 or newer. No Python packages are required.

```bash
python3 scripts/setup.py
```

Choose **3** to explore the [offline investigation](../demo/index.html) immediately. This opens a local HTML file with synthetic data and skips Docker and Ollama entirely. Add `--no-browser` to print the link instead.

## Run the pipeline

Choices **1** and **2** need a running local Docker Engine with Compose v2 and a trusted Ollama server with a model already installed. Use a current Docker release. Check `docker info` and `docker compose version` if setup cannot connect.

1. Press **Enter** for bundled synthetic alerts. This mode masks `10.x` and `192.168.x` addresses, shows the reasoning for each bundled alert, disables feedback and mounts no sensor directory. Other demo deployments withhold reasoning. Choose **2** only when ready to process live alerts. Supply a dedicated directory containing a readable, regular `eve.json` and your internal networks in CIDR notation. Setup checks file metadata. On startup, ingest gets read-only access to the **entire directory** and can send alert details to the selected Ollama server.
2. Enter the address Docker can use to reach Ollama and a tag from `ollama list`. The default uses `http://host.docker.internal:11434`. Inside a container, `localhost` refers to that container. For another machine, use a trusted private address. Plain HTTP does not encrypt alert data.
3. Keep port **8084** or choose a free port. Review the source, destination, model, storage and dashboard address. Press **Enter** to cancel or type **y** to proceed. Docker may download a Python image and build dependencies. A disposable container checks Ollama's model list without mounting logs, running inference or downloading a model.
4. After startup, follow the first investigation checklist at [localhost:8084](http://localhost:8084/overview?welcome=1) or the link printed for your port. The first verdict can take time. A live installation needs incoming Suricata alerts.

The dashboard publishes on IPv4 loopback only. Anyone with access to the local port may read it. Use a trusted computer. For shared deployments, authentication, backups and retention, see [operations](operations.md).

## Your first investigation

![First investigation guide on the installed dashboard with synthetic alerts](assets/first-investigation.png)

Choose **Open triage queue** to see both policy and model decisions. Select
**Open first alert** or pick a row yourself. Use **Show reasoning** to compare
the verdict with the original evidence, then **Finish guide**. No feedback is
submitted. You can dismiss the guide at any time and reopen it from Overview.
Only the step number or dismissal flag is kept in browser storage.

## Stop, restart or troubleshoot

Setup ignores the checkout's `.env` and Compose overrides. Each source gets a separate project, frozen Compose settings and private data directory. Setup refuses to reuse an existing project or directory. Keep the checkout in place because the generated settings use absolute paths.

From the same checkout, choose the command you need. Replace `demo` with `live` to manage the live installation.

```bash
python3 scripts/setup.py status demo
python3 scripts/setup.py logs demo
python3 scripts/setup.py stop demo
python3 scripts/setup.py start demo
```

Stopping preserves the database in `.triagewall/demo/data` or `.triagewall/live/data`. To start over, stop the matching project first and move its entire mode directory to a safe backup location outside the checkout. Keep live data private. Starting fresh can reprocess old alerts.

- **Ollama unreachable** — Check that Ollama is running and reachable from Docker. A Linux service listening only on host loopback may reject traffic from the Docker bridge. Use a private interface and restrict access to trusted clients with a firewall. Never expose an unauthenticated model server to the internet.
- **Missing model** — Choose another installed tag or explicitly download the default on the Ollama host with `ollama pull hf.co/gabriellarson/Foundation-Sec-8B-Instruct-GGUF:Q5_K_M`. Rerun setup after the download.
- **Startup or permissions error** — Read the logs above. Check Docker file sharing and that your account has access to the data and sensor directories. Retry with the start command after fixing the cause. Keep the live log mount read-only.
- **Port busy** — Choose another port, such as 8085, to run both modes side by side. If the browser stays closed, copy the printed link into a browser on the Docker host.
