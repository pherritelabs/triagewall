const assert = require("node:assert/strict");
const test = require("node:test");
const { createGuide } = require("../triagewall/dashboard/static/onboarding.js");

function storage() {
  const values = new Map();
  return { values, getItem: key => values.get(key), setItem: (key, value) => values.set(key, value) };
}

test("ordinary visits stay quiet and do not track investigations", () => {
  const store = storage();
  const guide = createGuide(store, false);
  guide.advance(1);
  assert.equal(guide.open, false);
  assert.equal(store.values.size, 0);
});

test("welcome, reload, dismissal and explicit restart store only checklist state", () => {
  const store = storage();
  const guide = createGuide(store, true);
  assert.equal(guide.open, true);
  guide.advance(1);
  const next = createGuide(store, false);
  assert.equal(next.progress, 1);
  next.advance(2);
  next.advance(1);
  assert.equal(next.progress, 2);
  next.dismiss();
  const dismissed = createGuide(store, true);
  assert.equal(dismissed.open, false);
  dismissed.start();
  assert.equal(dismissed.progress, 0);
  assert.equal(dismissed.open, true);
  dismissed.advance(1);
  dismissed.advance(2);
  dismissed.advance(3);
  assert.equal(createGuide(store, false).progress, 3);
  assert.deepEqual([...store.values.values()], ["3"]);
});

test("blocked or malformed browser storage never breaks the guide", () => {
  const blocked = { getItem() { throw Error(); }, setItem() { throw Error(); } };
  const guide = createGuide(blocked, true);
  guide.advance(1);
  assert.equal(guide.progress, 1);
  guide.dismiss();
  assert.equal(guide.open, false);
  assert.equal(createGuide({ getItem: () => "bad" }, false).open, false);
});

test("the installed guide handles empty queues, navigation and completion without API calls", () => {
  const fs = require("node:fs");
  const vm = require("node:vm");
  const source = fs.readFileSync(require.resolve("../triagewall/dashboard/static/onboarding.js"), "utf8");
  const elements = {};
  const get = id => elements[id] ??= {
    querySelectorAll: () => [get("one"), get("two"), get("three")],
    classList: { toggle() {} }, querySelector: () => ({}),
    setAttribute() {}, removeAttribute() {}, focus() {}, scrollIntoView() {},
  };
  const location = { search: "?welcome=1", assign(url) { this.search = new URL(url, "http://test").search; } };
  const window = { localStorage: storage() };
  vm.runInNewContext(source, { window, document: { getElementById: get, querySelector: get }, location, URLSearchParams });
  const update = window.updateInvestigationGuide;
  update("overview", "route");
  update("overview", "stats", true);
  assert.match(get("guideHint").textContent, /No decisions yet/);
  const action = get("guideAction");
  action.onclick();
  assert.equal(new URLSearchParams(location.search).get("model"), "all");
  update("triage", "route");
  update("triage", "queue", true);
  assert.equal(action.hidden, true);
  assert.match(get("guideHint").textContent, /Waiting/);
  update("triage", "queue", false);
  assert.equal(action.textContent, "Open first alert");
  update("detail", "route");
  assert.equal(action.hidden, true);
  update("detail", "alert");
  update("triage", "queue", true); // Ignore stale results after navigation.
  assert.equal(action.textContent, "Show reasoning");
  action.onclick();
  assert.equal(get("guideProgress").textContent, "3 of 3 complete");
  get("guideDismiss").onclick();
  assert.equal(get("investigationGuide").hidden, true);
});
