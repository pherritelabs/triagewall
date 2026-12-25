"""Build the offline demo exclusively from allowlisted source assets."""
import argparse
import base64
import hashlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "triagewall/dashboard/static"
DEMO = ROOT / "demo"


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Dashboard markup changed near {old!r}")
    return text.replace(old, new)


def build():
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    # The installed console's first-run guide is separate from the offline case.
    html = re.sub(r"      <!-- guide-start -->.*?<!-- guide-end -->\n\n", "", html, flags=re.S)
    html = re.sub(r'^.*(?:/static/onboarding.css|id="guideStart").*\n', "", html, flags=re.M)
    # Skip the whole credential/editor view, including its forms and script.
    start = html.index('<section class="view-panel configuration-page"')
    end = html.index('<section class="view-panel detail-page"', start)
    html = html[:start] + html[end:]
    html = re.sub(r'<a href="/configuration".*?</a>', "", html, flags=re.S)
    html = re.sub(r"<span><kbd>[ADU]</kbd> .*?</span>", "", html)
    mark = base64.b64encode((STATIC / "triagewall-mark.svg").read_bytes()).decode()
    html = html.replace("/static/triagewall-mark.svg", "data:image/svg+xml;base64," + mark)
    styles = (STATIC / "dashboard.css").read_text(encoding="utf-8") + "\n" + (DEMO / "demo.css").read_text(encoding="utf-8")
    html = replace_once(html, '<link rel="stylesheet" href="/static/dashboard.css">',
                        f"<style>{styles}</style>")
    html = "\n".join(line.rstrip() for line in html.split("\n"))
    html = html.replace('href="/', 'href="#/')
    html = replace_once(html, "Demo workspace", "Interactive demo")
    html = replace_once(html, "Addresses are masked and feedback is disabled.</span>",
                        'Synthetic alerts · Read only</span>'
                        '<a href="https://github.com/pherritelabs/triagewall" '
                        'target="_blank" rel="noreferrer">Star on GitHub ↗</a>')
    html = html.replace("Return to live", "Return to newest")
    hero = '<section class="prefilter-hero panel"'
    html = replace_once(html, hero, '''<a class="case-link" href="#/triage/5000?model=llm">
          <strong>SSH login after repeated failures</strong>
          <span>Follow one address across Suricata and Wazuh.</span>
          <b>Investigate login →</b>
        </a>

        ''' + hero)
    dashboard = (STATIC / "dashboard.js").read_text(encoding="utf-8")
    dashboard = re.sub(r"^ +window\.updateInvestigationGuide.*\n", "", dashboard, flags=re.M)
    dashboard = replace_once(dashboard, 'href="/triage/', 'href="#/triage/')
    dashboard = replace_once(dashboard, 'setAttribute("href", `/triage', 'setAttribute("href", `#/triage')
    dashboard = dashboard.replace("Live · ", "Snapshot · ").replace("live queue refresh paused", "snapshot")
    dashboard = dashboard.replace("Adjust the filters or wait for the next event.", "Adjust the filters.")
    # Inject dependencies only inside the demo. No global fetch override or live fallback.
    script = "\n".join([
        (DEMO / "data.js").read_text(encoding="utf-8"), (DEMO / "routes.js").read_text(encoding="utf-8"),
        "(function (window, fetch, startIndependentPolling) {", dashboard,
        "})(demoWindow(window), createDemo(), ({loadMain, loadSpc}) => { loadMain(); loadSpc(); });",
    ])
    if "</script" in script.lower():
        raise ValueError("Unexpected script terminator")
    digest = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
    policy = ("default-src 'none'; connect-src 'none'; img-src data:; style-src 'unsafe-inline'; "
              f"script-src 'sha256-{digest}'; base-uri 'none'; form-action 'none'")
    html = replace_once(html, "<head>", f'<head>\n  <meta http-equiv="Content-Security-Policy" content="{policy}">')
    html = html[:html.index('<script src="/static/polling.js">')] + f"<script>{script}</script>\n</body>\n</html>\n"
    return html


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Fail if the committed demo is stale")
    args = parser.parse_args()
    output = DEMO / "index.html"
    result = build()
    if args.check:
        if not output.exists() or output.read_text(encoding="utf-8") != result:
            raise SystemExit("Run python3 scripts/build_demo.py and commit demo/index.html")
    else:
        output.write_text(result, encoding="utf-8")
