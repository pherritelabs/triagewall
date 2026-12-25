// Only a step number or a dismissal flag leaves this page for browser storage.
function createGuide(storage, welcome) {
  const key = "triagewall.first-investigation.v1";
  let saved;
  try { saved = storage?.getItem(key); } catch { /* Private browsing. */ }
  let state = /^[0-3]$/.test(saved) ? Number(saved) : -1;
  function save(value) {
    state = value === "closed" ? -1 : value;
    try { storage?.setItem(key, String(value)); } catch { /* Continue in memory. */ }
  }
  if (welcome && state < 0 && saved !== "closed") save(0);
  return {
    get open() { return state >= 0; },
    get progress() { return state; },
    start() { save(0); },
    dismiss() { save("closed"); },
    advance(step) {
      if (state >= 0 && step > state && step <= 3) save(step);
    },
  };
}

if (typeof module !== "undefined") module.exports = { createGuide };
else {
  let storage;
  try { storage = window.localStorage; } catch { /* Storage may be disabled. */ }
  const welcome = new URLSearchParams(location.search).get("welcome") === "1";
  const guide = createGuide(storage, welcome);
  const byId = id => document.getElementById(id);
  const panel = byId("investigationGuide");
  const start = byId("guideStart");
  const action = byId("guideAction");
  const dismiss = byId("guideDismiss");
  const steps = [...panel.querySelectorAll("li")];
  let view, ready, empty;

  function queue() {
    // Keep the guide available when the browser disallows persistent storage.
    location.assign("/triage?model=all&welcome=1");
  }

  function render() {
    start.hidden = view !== "overview" || guide.open;
    panel.hidden = !guide.open || !["overview", "triage", "detail"].includes(view);
    if (panel.hidden) return;
    const done = guide.progress === 3;
    steps.forEach((step, index) => {
      step.classList.toggle("complete", index < guide.progress);
      step.querySelector("span").textContent = index < guide.progress ? "✓" : index + 1;
      if (index === guide.progress) step.setAttribute("aria-current", "step");
      else step.removeAttribute("aria-current");
    });
    // Polling should not repeatedly announce unchanged progress to screen readers.
    const progress = byId("guideProgress");
    const status = guide.progress + " of 3 complete";
    if (progress.textContent !== status) progress.textContent = status;
    dismiss.textContent = done ? "Finish guide" : "Dismiss";
    function prompt(text, label, run) {
      byId("guideHint").textContent = text;
      action.hidden = !label;
      action.textContent = label || "";
      action.onclick = run || null;
    }
    if (done) {
      prompt("Guide complete. You can explore related activity or return to the queue. The guide sends no feedback.");
    } else if (view === "overview") {
      prompt(empty
        ? "No decisions yet. Check that your alert source and ingest service are running. The queue updates automatically."
        : "Start with all decisions, including alerts handled by policy. This guide never submits feedback.",
        "Open triage queue", queue);
    } else if (!ready) {
      prompt(view === "detail" ? "Once the alert loads, compare the verdict with its evidence." : "Choose an alert once the queue loads.");
    } else if (view === "triage") {
      if (empty) {
        const params = new URLSearchParams(location.search);
        const filtered = ["signature", "source", "verdict", "review"].some(key => params.get(key))
          || params.get("model") !== "all";
        if (filtered) prompt("No matches. Clear the filters to include both model and policy decisions.", "Show all decisions", queue);
        else prompt("Waiting for a decision. Check your alert source and ingest service. This queue refreshes automatically.");
      } else {
        prompt("Choose any row to inspect its source, verdict and confidence.", "Open first alert",
          () => document.querySelector("#verdicts .decision-card")?.click());
      }
    } else {
      prompt("Compare the verdict with the sensor evidence. Does the explanation account for what happened?", "Show reasoning", () => {
        const reasoning = document.querySelector(".analysis-reasoning");
        if (!reasoning) return;
        guide.advance(3);
        render();
        reasoning.tabIndex = -1;
        reasoning.focus({ preventScroll: true });
        reasoning.scrollIntoView({ block: "center" });
      });
    }
  }

  start.onclick = () => {
    guide.start();
    render();
    action.focus();
  };
  dismiss.onclick = () => {
    guide.dismiss();
    render();
    const target = view === "overview" ? start : document.querySelector("[data-view]:not([hidden])");
    if (target !== start) target.tabIndex = -1;
    target.focus({ preventScroll: true });
  };
  window.updateInvestigationGuide = (route, event, isEmpty) => {
    if (event === "route") {
      view = route;
      ready = false;
      empty = false;
    } else {
      if (route !== view) return;
      ready = true;
      empty = isEmpty;
      if (event === "queue") guide.advance(1);
      if (event === "alert") guide.advance(2);
    }
    render();
  };
}
