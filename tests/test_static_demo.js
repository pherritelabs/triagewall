const test = require("node:test");
const assert = require("node:assert/strict");
const { createDemo } = require("../demo/data.js");
const request = createDemo(Date.UTC(2026, 11, 24, 12));
const read = async path => (await request("/api/v1/" + path)).json();

test("overview and timeline count exactly the same synthetic records", async () => {
  const { stats, mode } = await read("stats");
  const { buckets } = await read("timeline");
  assert.equal(mode, "demo");
  assert.equal(buckets.length, 24);
  assert.equal(buckets.reduce((n, b) => n + b.total_alerts, 0), stats.today_total);
  assert.equal(stats.today_total, stats.today_llm + stats.today_prefilter);
  assert.equal(stats.today_total, stats.fp + stats.real + stats.unc);
  assert.ok((await read("spc-anomalies")).anomalies.length);
});

test("queue paging, exact address, asset and source filters", async () => {
  const first = await read("verdicts?model=llm&limit=50");
  const second = await read("verdicts?model=llm&limit=50&cursor=" + first.next_cursor);
  assert.equal(first.verdicts.length, 50);
  assert.ok(second.verdicts.length);
  assert.ok(first.verdicts.at(-1).id > second.verdicts[0].id);
  const result = await read("verdicts?source=wazuh&signature=bastion&review=unreviewed");
  assert.ok(result.search_window && result.verdicts.length);
  assert.ok(result.verdicts.every(v => v.sensor_context.source === "wazuh" && !v.human_verdict));
  assert.equal((await read("verdicts?signature=203.0.113.4")).verdicts.length, 0);
  assert.ok((await read("verdicts?signature=203.0.113.42")).verdicts.length);
  assert.ok((await read("verdicts?model=prefilter")).verdicts.every(v => v.model_used === "prefilter"));
});

test("featured SSH investigation connects both sensors and respects search scope", async () => {
  const { verdicts, search_window } = await read("verdicts?signature=ssh&model=llm");
  const path = "verdicts/" + verdicts[0].id;
  const detail = await read(path);
  assert.equal(detail.mode, "demo");
  const info = await read(path + "/investigation?signature=ssh&model=llm");
  assert.equal(info.search_window, search_window);
  assert.equal(info.neighbors.next.id, verdicts[1].id);
  assert.ok(info.related[0].alerts.some(v => v.sensor_context.source !== detail.verdict.sensor_context.source));
  assert.ok(info.recurrence.occurrences >= 1);
});

test("unknown routes and writes fail closed", async () => {
  assert.equal((await request("/api/v1/config")).status, 404);
  assert.equal((await request("/api/v1/verdicts/999999")).status, 404);
  assert.equal((await request("/api/v1/feedback/1", {method:"POST"})).status, 405);
});

test("standalone file includes dashboard and blocks network access", () => {
  const html = require("node:fs").readFileSync(__dirname + "/../demo/index.html", "utf8");
  assert.match(html, /connect-src 'none'/);
  assert.match(html, /function renderInvestigation/);
  assert.match(html, /#\/triage\/5000/);
  assert.doesNotMatch(html, /configCredentialForm|data-view="configuration"|<script src=|href="\//);
});
