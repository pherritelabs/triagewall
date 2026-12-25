// All records are invented. No sensor, database, saved configuration or model is read.
const scenarios = [
  // sensor, rule, signature, verdict, confidence, source, destination, asset, service, port, reasoning
  ["wazuh", 5715, "SSH login accepted after repeated failures", "real", .96,
    "203.0.113.42", "10.20.0.8", "bastion", "ssh", 22,
    "The bastion accepted a login from the same address that just failed authentication repeatedly. Check the account owner and session activity before closing this alert."],
  ["suricata", 2010935, "SSH connection burst to public bastion", "real", .94,
    "203.0.113.42", "10.20.0.8", "bastion", "ssh", 22,
    "One external address opened many short connections to the SSH service. Compare the source with authentication results on the bastion."],
  ["wazuh", 5710, "SSH authentication failure for unknown user", "uncertain", .67,
    "203.0.113.42", "10.20.0.8", "bastion", "ssh", 22,
    "An unknown user attempted to sign in. A failed attempt alone does not establish access. Look for later accepted logins from this address."],
  ["suricata", 2024201, "TLS connection to a new file mirror", "uncertain", .62,
    "10.20.0.31", "198.51.100.11", "build-runner", "tls", 443,
    "The build runner contacted a new mirror. Check the dependency change and the scheduled build before trusting the destination."],
  ["wazuh", 550, "Integrity checksum changed on application server", "false_positive", .91,
    "10.20.0.20", "10.20.0.15", "web-edge", "ssh", 22,
    "The application file changed during the scheduled release. The recorded checksum matches the approved build."],
  ["suricata", 2027300, "HTTP requests to restricted admin paths", "real", .92,
    "192.0.2.19", "10.20.0.15", "web-edge", "http", 80,
    "Several restricted paths were requested in quick succession. Check the access log for successful responses. The requests alone do not prove access."],
  ["suricata", 2030142, "Large outbound TLS transfer to backup storage", "false_positive", .98,
    "10.20.0.12", "198.51.100.24", "vault", "tls", 443,
    "The destination is the backup provider and the volume fits the nightly snapshot window."],
  ["suricata", 2100498, "Internal DNS lookup from monitoring host", "false_positive", 1,
    "10.20.0.9", "10.20.0.53", "monitor", "dns", 53,
    "Policy matched the monitoring host, internal resolver and UDP port 53. No model call was needed."],
  ["suricata", 2100365, "Scheduled HTTPS health check", "false_positive", 1,
    "10.20.0.9", "10.20.0.15", "monitor", "tls", 443,
    "Policy matched the approved monitor and web service on TCP port 443. Other sources remain in scope for review."],
];

function makeRecord(index, id, time) {
  const [source, signature_id, signature, verdict, confidence, src_ip, dest_ip,
    hostname, service, dest_port, reasoning] = scenarios[index];
  const policy = index >= 7;
  const isHost = source === "wazuh";
  const timestamp = new Date(time).toISOString();
  const agent = isHost ? { id: index === 4 ? "015" : "008", name: hostname, ip: dest_ip } : null;
  const asset = {hostname, role: service, criticality: policy ? "low" : "high"};
  const asset_context = [3, 6, 7, 8].includes(index) ? {source: asset} : {destination: asset};
  const severity = verdict === "real" ? 1 : verdict === "uncertain" ? 2 : 3;
  const flow = {src_ip, dest_ip, src_port: 40000 + id, dest_port, proto: service === "dns" ? "UDP" : "TCP"};
  const raw = isHost ? {
    timestamp, agent, manager: {name: "lab-manager"}, location: index === 4 ? "syscheck" : "/var/log/auth.log",
    decoder: {name: index === 4 ? "syscheck" : "sshd"},
    rule: {id: String(signature_id), level: 10 - severity, description: signature,
      groups: index === 4 ? ["syscheck"] : ["sshd", "authentication"]},
    data: {srcip: src_ip, dstuser: index === 2 ? "guest" : "deploy"},
  } : {
    timestamp, ...flow, event_type: "alert", flow_id: 870000 + id, in_iface: "eth0",
    pkt_src: "wire/pcap", app_proto: service,
    alert: {signature_id, signature, severity, action: "allowed", gid: 1, rev: 2},
  };
  const reviewed = !policy && id < 4998 && id % 3 === 0;
  const corrected = reviewed && verdict !== "uncertain" && id % 15 === 0;
  return {
    id, timestamp, processed_at: timestamp, ...flow, signature_id, signature, verdict,
    confidence, severity, category: service.toUpperCase(), reasoning, asset_context,
    model_used: policy ? "prefilter" : "Foundation-Sec-8B",
    sensor_context: {source, agent, instance: isHost ? "lab-manager" : "edge-01", event_id: String(id)},
    raw_alert: JSON.stringify(raw),
    human_verdict: reviewed ? (corrected ? "uncertain" : verdict) : null,
    reviewed_at: reviewed ? new Date(time + 60000).toISOString() : null,
    agreed: reviewed && !corrected,
    human_notes: corrected ? "Waiting for confirmation from the service owner." : null,
  };
}

function createDemo(now = Date.now()) {
  const rows = [];
  const buckets = [];
  const hour = 3600000;
  // Three linked records lead the queue. Each remaining hour has a different load.
  for (let h = 0; h < 24; h++) {
    const count = 115 + (h * 71 % 93) + (h === 5 || h === 14 ? 135 : 0);
    const model = h === 0 ? 6 : 2 + h % 4;
    buckets.unshift({timestamp: new Date(now - h * hour).toISOString(),
      total_alerts: count, prefilter_percentage: 100 * (count - model) / count});
    for (let i = 0; i < count; i++) {
      const index = i < model ? (h === 0 && i < 3 ? i : 3 + (h + i) % 4) : 7 + i % 2;
      rows.push(makeRecord(index, 5000 - rows.length, now - h * hour - 12000 - Math.floor(i * hour / count)));
    }
  }
  const models = rows.filter(v => v.model_used !== "prefilter");
  const count = verdict => models.filter(v => v.verdict === verdict).length;
  const stats = {
    today_total: rows.length, total: rows.length, today_llm: models.length,
    today_prefilter: rows.length - models.length, real: count("real"), unc: count("uncertain"),
    fp: rows.length - models.length + count("false_positive"),
    model_real_count: count("real"), model_uncertain_count: count("uncertain"),
    model_fp_count: count("false_positive"), reviewed: models.filter(v => v.human_verdict).length,
    agreed: models.filter(v => v.agreed).length,
    unreviewed_model_count: models.filter(v => !v.human_verdict).length,
  };
  const anomalies = [
    {detected_at: rows[1].timestamp, ip: rows[1].src_ip, feature: "alert_rate",
      note: "SSH connection rate exceeded the bastion’s usual range."},
    {detected_at: rows[3].timestamp, ip: rows[3].src_ip, signature_id: rows[3].signature_id,
      feature: "novel_signature", note: "First observation of this mirror on the build runner."},
  ];

  return async function request(path, options = {}) {
    if (options.method && options.method !== "GET") return new Response(null, {status: 405});
    const {pathname, searchParams: params} = new URL(path, "https://demo.invalid");
    const reply = data => Response.json({mode: "demo", ...data});
    const missing = () => new Response(null, {status: 404});
    if (pathname === "/api/health") return reply({status: "ok", last_alert_age_seconds: 12,
      storage: {total_on_disk_bytes: 12582912}});
    if (pathname === "/api/v1/stats") return reply({stats});
    if (pathname === "/api/v1/timeline") return reply({buckets});
    if (pathname === "/api/v1/spc-anomalies") return reply({anomalies, count_24h: anomalies.length});
    const match = pathname.match(/^\/api\/v1\/verdicts(?:\/(\d+)(\/investigation)?)?$/);
    if (!match) return missing();
    const event = rows.find(v => v.id === Number(match[1]));
    if (match[1] && !event) return missing();
    if (event && !match[2]) return reply({verdict: event});

    const term = (params.get("signature") || "").toLowerCase();
    const scope = term ? {search_window: "synthetic-day", search_scope: {
      truncated: false, candidates_in_scope: rows.length, candidate_limit: rows.length}} : {};
    const filtered = rows.filter(v => {
      const review = !v.human_verdict ? "unreviewed" : v.agreed ? "agreed" : "corrected";
      const model = v.model_used === "prefilter" ? "prefilter" : "llm";
      const fields = {model, review, source: v.sensor_context.source, verdict: v.verdict};
      return Object.entries(fields).every(([k, val]) => !params.has(k) || params.get(k) === val)
        && (!term || v.signature.toLowerCase().includes(term) || [v.src_ip, v.dest_ip].includes(term)
          || Object.values(v.asset_context).some(a => a.hostname.includes(term)));
    });
    if (!event) {
      const offset = Number(params.get("cursor")) || 0;
      const end = offset + Math.min(50, Number(params.get("limit")) || 50);
      return reply({...scope, verdicts: filtered.slice(offset, end),
        next_cursor: end < filtered.length ? String(end) : null});
    }
    const pos = filtered.indexOf(event);
    const repeats = rows.filter(v => v.signature_id === event.signature_id
      && v.sensor_context.source === event.sensor_context.source);
    const related = rows.filter(v => v !== event && v.src_ip === event.src_ip);
    return reply({...scope, window_hours: 24,
      neighbors: {previous: filtered[pos - 1], next: pos >= 0 ? filtered[pos + 1] : null},
      recurrence: {available: true, candidates_examined: rows.length, occurrences: repeats.length,
        signature_id: event.signature_id, source_type: event.sensor_context.source,
        first_seen: repeats.at(-1).timestamp, last_seen: repeats[0].timestamp,
        [event.verdict + "_count"]: repeats.length},
      related: [{label: "Same source address", reason: "Most recent alerts from " + event.src_ip,
        exact: true, alerts: related.slice(0, 4)}],
    });
  };
}

if (typeof module !== "undefined") module.exports = {createDemo};
