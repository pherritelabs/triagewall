"""Start a separate, loopback-only TriageWall project with Docker Compose."""
import argparse
import ipaddress
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import time
import urllib.parse
import urllib.request
import webbrowser

ROOT = Path(__file__).resolve().parents[1]
MODEL = "hf.co/gabriellarson/Foundation-Sec-8B-Instruct-GGUF:Q5_K_M"
HOST = "http://host.docker.internal:11434"
GATEWAY = "host.docker.internal:host-gateway"


class SetupError(Exception):
    pass


def docker(*args, settings=None, stream=False):
    # Shell variables take precedence over --env-file in Compose.
    env = {k: v for k, v in os.environ.items()
           if k.startswith("DOCKER_") or k in ("HOME", "PATH", "USERPROFILE", "SYSTEMROOT", "XDG_RUNTIME_DIR")}
    result = subprocess.run(["docker", *args], cwd=ROOT, env={**env, **(settings or {})},
                            text=True, stdout=None if stream else subprocess.PIPE)
    if result.returncode:
        raise SetupError(f"Docker {args[0]} failed. Check the message above and see docs/setup.md.")
    return (result.stdout or "").strip()


def check_docker():
    if os.getenv("DOCKER_HOST") and not os.environ["DOCKER_HOST"].startswith(("unix://", "npipe://")):
        raise SetupError("Unset remote DOCKER_HOST and select a local Docker context.")
    try:
        context = docker("context", "inspect", "--format", "{{.Endpoints.docker.Host}}")
        if not context.startswith(("unix://", "npipe://")):
            raise SetupError("Select a local Docker context so paths and localhost refer to this computer.")
        docker("info", "--format", "{{.ServerVersion}}")
        docker("compose", "version")
    except (FileNotFoundError, SetupError) as error:
        raise SetupError(f"{error}\nStart local Docker and check 'docker info' and 'docker compose version'.") from error


def check_project(name):
    label = "label=com.docker.compose.project=" + name
    if docker("ps", "-aq", "--filter", label) or docker("network", "ls", "-q", "--filter", label):
        raise SetupError(f"Docker project {name} already exists. Use its original Compose file to manage it.")


def destination(mode):
    base = ROOT / ".triagewall"
    dest = base / mode
    if base.is_symlink() or dest.is_symlink() or dest.exists():
        raise SetupError(f"{dest} already exists or uses a symbolic link. No changes made. See docs/setup.md or run python3 scripts/setup.py status {mode}.")
    return dest


def endpoint(value):
    url = urllib.parse.urlsplit(value)
    if (url.scheme not in ("http", "https") or not url.hostname or url.username is not None
            or url.path not in ("", "/") or url.query or url.fragment or url.port == 0
            or not re.fullmatch(r"[a-zA-Z0-9.\-:\[\]]+", url.netloc)):
        raise ValueError("Enter an HTTP(S) origin without credentials or a path.")
    if url.hostname.rstrip(".") in ("localhost", "::1", "0.0.0.0") or url.hostname.startswith("127."):
        raise ValueError("Container localhost points to itself. Use host.docker.internal or a private host.")
    return value.rstrip("/")


def sensor_dir(value):
    path = Path(value).expanduser().resolve()
    eve = path / "eve.json"
    if (not value or path == Path(path.anchor) or path == Path.home() or path == ROOT
            or eve.is_symlink() or not eve.is_file() or not os.access(eve, os.R_OK)):
        raise ValueError("Choose a dedicated log directory with a readable, regular eve.json file.")
    return path


def model_name(value):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/-]*", value):
        raise ValueError("Use a model name from 'ollama list', including its tag.")
    return value


def has_model(tags, model):
    names = {model}
    if ":" not in model.split("/")[-1]:
        names.add(model + ":latest")
    return any(isinstance(item, dict) and item.get("name") in names
               for item in tags.get("models", []))


def verify_model(host, model):
    # No sensor or data mounts. Check network access from Docker, not the host.
    probe = ("import sys, urllib.request; "
             "print(urllib.request.urlopen(sys.argv[1], timeout=8).read(4194304).decode())")
    try:
        tags = json.loads(docker("run", "--rm", "--add-host", GATEWAY, "python:3.12-slim",
                                 "python", "-c", probe, host + "/api/tags"))
        found = has_model(tags, model)
    except (SetupError, ValueError, TypeError, AttributeError) as error:
        raise SetupError("Cannot list Ollama models from Docker. Check the private address, "
                         "Ollama listener and firewall. See docs/setup.md.") from error
    if not found:
        raise SetupError(f"Model missing. Choose an installed tag or run on your Ollama host:\n  ollama pull {model}")


def free_port(value):
    if not value.isdecimal() or not 1024 <= int(value) <= 65535:
        raise ValueError("Choose a port from 1024 to 65535.")
    try:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", int(value)))
    except OSError as error:
        raise ValueError("Port unavailable. Try another, such as 8085.") from error
    return int(value)


def networks(value):
    return ", ".join(str(ipaddress.ip_network(part.strip())) for part in value.split(","))


def ask(label, default, validate):
    while True:
        value = input(f"{label} [{default}] ").strip() or default
        try:
            return validate(value)
        except ValueError as error:
            print(error)


def render(mode, data, sensor, port, host, model, subnets):
    """Freeze the shipped Compose defaults, with no operator .env or override file."""
    settings = dict(HOST_DATA_DIR=str(data), DEMO_MODE=str(mode == "demo").lower(),
                    DASHBOARD_PORT=str(port), OLLAMA_HOST=host, OLLAMA_MODEL=model,
                    INTERNAL_SUBNETS=subnets)
    raw = docker("compose", "--env-file", os.devnull, "-p", "triagewall-guided-" + mode,
                 "-f", "docker-compose.yml", "config", "--format", "json", settings=settings)
    config = json.loads(raw)
    services = config["services"]
    # Capability-dropped migration jobs need the owner's UID to write a private bind mount.
    if hasattr(os, "getuid"):
        for service in services.values():
            service["user"] = f"{os.getuid()}:{os.getgid()}"
    services["dashboard"]["ports"] = [f"127.0.0.1:{port}:{port}"]
    if mode == "demo":
        # Safe only because this project processes nothing but bundled fixtures.
        services["dashboard"]["environment"]["TRIAGEWALL_DEMO_SHOW_REASONING"] = "true"
    ingest = services["ingest"]
    ingest["extra_hosts"] = [GATEWAY]
    ingest["volumes"] = [v for v in ingest["volumes"] if v["target"] != "/var/log/suricata"]
    if sensor:
        ingest["volumes"].append(dict(type="bind", source=str(sensor), target="/var/log/suricata",
                                      read_only=True, bind={"create_host_path": False}))
    return config


def ready(url):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for _ in range(60):
        try:
            with opener.open(url, timeout=2) as response:
                if response.status == 200 and b'data-view="triage"' in response.read():
                    return
        except OSError:
            pass
        time.sleep(1)
    raise SetupError(f"Dashboard did not respond yet. Check the logs and retry {url}.")


def install(browser):
    print("\nTriageWall  /  Guided setup\n\n1 of 4   Choose how to start")
    print("1  Synthetic alerts (recommended, read-only demo)\n2  Live Suricata (shares a log directory read-only)\n3  Open offline demo (no Docker or Ollama)")
    while True:
        choice = input("Choose a source [1] ").strip() or "1"
        if choice == "3":
            show_link((ROOT / "demo/index.html").as_uri(), browser)
            return
        if choice in ("1", "2"):
            break
        print("Enter 1, 2 or 3.")
    print("\n2 of 4   Check local Docker and Compose")
    check_docker()
    mode = "demo" if choice == "1" else "live"
    dest = destination(mode)
    project = "triagewall-guided-" + mode
    check_project(project)
    sensor = None
    subnets = "10.0.0.0/24, 192.168.1.0/24"
    if mode == "live":
        sensor = ask("Suricata directory containing eve.json", "/var/log/suricata", sensor_dir)
        subnets = ask("Internal networks, comma-separated CIDRs", subnets, networks)
    print("\n3 of 4   Connect Ollama and choose a dashboard port\nUse a trusted server reachable from Docker. Press Enter to accept each default.")
    host = ask("Ollama address", HOST, endpoint)
    model = ask("Installed model", MODEL, model_name)
    port = ask("Dashboard port", "8084", free_port)
    url = f"http://localhost:{port}/overview?welcome=1"
    print(f"\n4 of 4   Review before starting\n\nProject     {project}\nSource      {sensor or 'Bundled fixtures only'}\n"
          f"Networks    {subnets}\nOllama      {host}  {model}\nStorage     {dest / 'data'}\n"
          f"Dashboard   {url} (this computer only)\n"
          "Docker may download images and packages. Setup checks the model without pulling it.")
    if sensor:
        print("Live alert details may be sent to this Ollama server. The entire log directory will be mounted read-only.")
    if input("Check Ollama and start this project? [y/N] ").strip().lower() not in ("y", "yes"):
        print("Cancelled. No settings saved.")
        return

    print("Checking Ollama from Docker…")
    verify_model(host, model)
    config = render(mode, dest / "data", sensor, port, host, model, subnets)
    dest.mkdir(mode=0o700, parents=True, exist_ok=False)
    (dest / "data").mkdir(mode=0o700)
    path = dest / "compose.json"
    with path.open("x", encoding="utf-8") as output:
        # Compose interpolates dollar signs even inside JSON strings.
        output.write(json.dumps(config, indent=2).replace("$", "$$") + "\n")
    command = "python3 scripts/setup.py"
    print(f"\nLogs    {command} logs {mode}\nStop    {command} stop {mode}\nStart   {command} start {mode}", flush=True)
    docker("compose", "--env-file", os.devnull, "-p", project, "-f", str(path),
           "up", "-d", "--build", stream=True)
    ready(url)
    print("Follow the first investigation checklist. The first alert may take a moment.")
    show_link(url, browser)


def show_link(url, browser):
    print(f"Open {url}")
    if browser:
        try:
            webbrowser.open(url)
        except (OSError, webbrowser.Error):
            print("Open the link above in your browser.")


ACTIONS = {
    "start": ("up", "-d"),
    "stop": ("down",),
    "status": ("ps", "-a"),
    "logs": ("logs", "--tail=30"),
}


def manage(mode, action):
    base = ROOT / ".triagewall"
    path = base / mode / "compose.json"
    if base.is_symlink() or path.parent.is_symlink() or path.is_symlink() or not path.is_file():
        raise SetupError(f"No regular guided {mode} configuration found. Run python3 scripts/setup.py first.")
    check_docker()
    docker("compose", "--env-file", os.devnull, "-p", "triagewall-guided-" + mode,
           "-f", str(path), *ACTIONS[action], stream=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-browser", action="store_true", help="print the dashboard link without opening it")
    parser.add_argument("action", nargs="?", choices=ACTIONS, help="manage a guided installation")
    parser.add_argument("mode", nargs="?", choices=("demo", "live"), help="which installation to manage")
    args = parser.parse_args()
    if args.action and not args.mode:
        parser.error("Choose demo or live, for example: python3 scripts/setup.py status demo")
    try:
        if args.action:
            manage(args.mode, args.action)
        else:
            install(not args.no_browser)
    except (EOFError, KeyboardInterrupt):
        print("\nSetup interrupted. If startup began, use the printed stop command.")
        return 1
    except (SetupError, OSError, ValueError) as error:
        print(f"Setup stopped. {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
