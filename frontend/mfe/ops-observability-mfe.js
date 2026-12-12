/* Micro Frontend: Platform Observability, Cache, NoSQL & CDC Stream (ops-observability-mfe) */
(function initOpsObservabilityMFE(global) {
  function esc(v = '') {
    return String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  }

  function renderDashboard(ctx) {
    const { obs, eventsData, nosqlData, manifest, remotes, icon } = ctx;
    const req = obs?.requests || {};
    const cache = obs?.cache || {};
    const nosql = obs?.nosql || {};
    const ev = obs?.events || {};
    const alerts = obs?.alerts || [];
    const traces = obs?.recent_traces || [];
    const events = eventsData?.events || [];

    return `
      <div class="stats-grid">
        <div class="stat-card"><span class="stat-icon blue">${icon('spark', 16)}</span><div><div class="stat-label">Requests & p95</div><div class="stat-value">${esc(req.total || 0)} · ${esc(req.p95_ms || 0)} ms</div><div class="stat-note">${esc(req.errors_5xx || 0)} server errors · OTel ${obs?.otel_enabled ? 'active' : 'off'}</div></div></div>
        <div class="stat-card"><span class="stat-icon">${icon('clock', 16)}</span><div><div class="stat-label">Cache (${esc(cache.backend || 'memory-ttl')})</div><div class="stat-value">${esc(cache.hit_rate_pct || 0)}% hit</div><div class="stat-note">${esc(cache.hits || 0)} hits · ${esc(cache.misses || 0)} misses · ${esc(cache.invalidations || 0)} invalidations</div></div></div>
        <div class="stat-card"><span class="stat-icon orange">${icon('book', 16)}</span><div><div class="stat-label">NoSQL (${esc(nosql.backend || 'local')})</div><div class="stat-value">${esc(nosql.total_documents || 0)} docs</div><div class="stat-note">${Object.entries(nosql.collections || {}).map(([k, v]) => `${esc(k)}:${v}`).join(' · ') || 'No collections'}</div></div></div>
        <div class="stat-card"><span class="stat-icon yellow">${icon('send', 16)}</span><div><div class="stat-label">CDC Events (${esc(ev.backend || 'outbox')})</div><div class="stat-value">${esc(ev.published_total || 0)}</div><div class="stat-note">${esc(ev.pending_outbox || 0)} pending · ${esc(ev.active_subscribers || 0)} SSE clients</div></div></div>
      </div>

      <div class="two-column" style="margin-top:16px">
        <div class="grid">
          <div class="card card-pad">
            <div class="section-head">
              <div><div class="eyebrow">Alerting Engine</div><h3 style="margin:4px 0 0">Real-Time SLO & Anomaly Alerts</h3></div>
              <button class="button secondary tiny" data-action="refresh-page">Refresh metrics</button>
            </div>
            <div class="grid" style="gap:8px;margin-top:10px">
              ${alerts.map((a) => `
                <div class="callout ${a.severity === 'critical' ? 'red' : 'blue'}" style="margin:0;display:flex;justify-content:space-between;align-items:center">
                  <div><strong>${esc(a.id)}</strong> (${esc(a.status)}) — ${esc(a.message)}</div>
                  <span class="badge ${a.severity === 'critical' ? 'red' : a.severity === 'warning' ? 'gold' : ''}">${esc(a.severity)}</span>
                </div>
              `).join('')}
            </div>
          </div>

          <div class="card card-pad">
            <div class="section-head">
              <div><div class="eyebrow">Event Streaming & CDC Outbox</div><h3 style="margin:4px 0 0">Recent Published Domain Events</h3></div>
              <button class="button small" data-action="toggle-sse-stream" id="sse-toggle-btn">Connect Live SSE</button>
            </div>
            <div id="sse-live-status" class="small-muted" style="margin-bottom:8px">SSE stream idle. Click Connect Live SSE to watch CDC events in real time.</div>
            <div class="table-wrap">
              <table>
                <thead><tr><th>Event Type</th><th>Topic</th><th>Aggregate</th><th>Status</th></tr></thead>
                <tbody id="cdc-events-tbody">
                  ${events.slice(0, 10).map((e) => `
                    <tr>
                      <td class="table-primary">${esc(e.event_type)}</td>
                      <td>${esc(e.topic)}</td>
                      <td>${esc(e.aggregate_type)} #${esc(e.aggregate_id)}</td>
                      <td>${esc(e.status)}</td>
                    </tr>
                  `).join('') || '<tr><td colspan="4">No CDC events recorded yet. Create a trip or run AI place agents.</td></tr>'}
                </tbody>
              </table>
            </div>
          </div>

          <div class="card card-pad">
            <div class="eyebrow">Request Traces</div>
            <h3 style="margin:4px 0 10px">Recent BFF API Traces (with X-Cache & Latency)</h3>
            <div class="table-wrap">
              <table>
                <thead><tr><th>Path</th><th>Status</th><th>Latency</th><th>Cache</th></tr></thead>
                <tbody>
                  ${traces.slice(0, 8).map((t) => `
                    <tr>
                      <td class="table-primary">${esc(t.method)} ${esc(t.path)}</td>
                      <td>${esc(t.status)}</td>
                      <td>${esc(t.duration_ms)} ms</td>
                      <td>${esc(t.cache_status)}</td>
                    </tr>
                  `).join('') || '<tr><td colspan="4">No API traces yet.</td></tr>'}
                </tbody>
              </table>
            </div>
          </div>
        </div>

        <aside class="grid">
          <div class="card card-pad">
            <div class="eyebrow">Micro Frontend (MFE) Registry</div>
            <h3 style="margin:4px 0 10px">Mounted Frontend Modules</h3>
            ${(manifest?.remotes || remotes || []).map((r) => `
              <div class="budget-row">
                <span><strong>${esc(r.name)}</strong><br><span class="small-muted">${esc(r.title || r.route)}</span></span>
                <span class="badge">${esc(r.owner || 'MFE')}</span>
              </div>
            `).join('')}
          </div>

          <div class="card card-pad">
            <div class="eyebrow">API Protocols & Legacy ACL</div>
            <h3 style="margin:4px 0 10px">GraphQL BFF & Legacy Java Adapter</h3>
            <p class="small-muted">TripSync exposes both REST (<code>/api/v1</code>) and GraphQL (<code>/graphql</code>) plus a sandbox Legacy Java SOAP/mTLS Anti-Corruption Layer.</p>
            <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:10px">
              <a class="button secondary small" href="/graphql" target="_blank" rel="noopener">Open GraphQL Explorer</a>
              <a class="button secondary small" href="/docs" target="_blank" rel="noopener">OpenAPI /docs</a>
              <button class="button small" data-action="test-legacy-acl">Test Legacy Java Adapter</button>
            </div>
            <pre id="legacy-acl-output" class="small-muted" style="margin-top:10px;white-space:pre-wrap;background:#f2f4ef;padding:8px;border-radius:8px;display:none"></pre>
          </div>

          <div class="card card-pad">
            <div class="eyebrow">Polyglot NoSQL Runs</div>
            <h3 style="margin:4px 0 10px">Recent AI Agent Snapshots</h3>
            ${(nosqlData?.recent_agent_runs || []).slice(0, 5).map((run) => `
              <div class="timeline-row">
                <div class="timeline-time">${esc(run.run_id)}</div>
                <div>
                  <div class="timeline-title">Place recommendation</div>
                  <div class="timeline-meta">${esc(run.provider)} · ${esc(run.recommendation_count)} top matches</div>
                </div>
              </div>
            `).join('') || '<p class="small-muted">Run the AI Place Agents to store a NoSQL snapshot.</p>'}
          </div>
        </aside>
      </div>
    `;
  }

  const mfe = {
    title: 'Observability & Platform Ops',
    route: 'observability',
    version: '1.1.0',
    render: renderDashboard,
  };

  global.TripSyncOpsMFE = mfe;
  global.TripSyncMFE?.register('ops-observability-mfe', mfe);
})(typeof window !== 'undefined' ? window : globalThis);
