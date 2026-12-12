/* Micro Frontend: AI Place Recommendation Agents (places-ai-mfe) */
(function initPlacesAIMFE(global) {
  function esc(v = '') {
    return String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  }

  function renderAgentPipeline(result) {
    if (!result || !Array.isArray(result.agent_traces) || !result.agent_traces.length) return '';
    return `
      <div class="card card-pad mfe-agent-pipeline" style="margin-bottom:16px">
        <div class="section-head">
          <div>
            <div class="eyebrow">Multi-Agent Place Pipeline · Run ${esc(result.run_id || 'local')}</div>
            <h3 style="margin:4px 0 0">5 collaborative AI agents</h3>
          </div>
          <div style="display:flex;gap:6px;flex-wrap:wrap">
            <span class="badge">${result.cache_hit ? 'Cache HIT' : 'Cache MISS'} (${esc(result.cache_backend || 'memory-ttl')})</span>
            <span class="badge gray">NoSQL: ${esc(result.nosql_collection || 'agent_runs')}</span>
          </div>
        </div>
        <div class="agent-steps-grid">
          ${result.agent_traces.map((t, idx) => `
            <div class="agent-step-card">
              <div class="agent-step-head">
                <span class="badge">0${idx + 1}</span>
                <strong>${esc(t.agent)}</strong>
                <span class="small-muted">${esc(t.duration_ms)} ms</span>
              </div>
              <div class="small-muted" style="font-weight:600;margin-top:4px">${esc(t.role)}</div>
              <p class="small-muted" style="margin:4px 0 0">${esc(t.summary)}</p>
            </div>
          `).join('')}
        </div>
      </div>
    `;
  }

  function renderDayPlan(result) {
    const plan = result?.day_plan || [];
    if (!plan.length) return '';
    return `
      <div class="card card-pad" style="margin-top:14px">
        <div class="eyebrow">ItineraryPlannerAgent · ${esc(result.itinerary_provider || plan[0]?.planner || 'Local rules')}</div>
        <h3 style="margin:5px 0 12px">Suggested Day-by-Day Place Sequence</h3>
        <div class="timeline-list">
          ${plan.map((day) => `
            <div class="timeline-row">
              <div class="timeline-time">Day ${day.day}</div>
              <div>
                <div class="timeline-title">Base stay: ${esc(day.base_stay)}</div>
                ${(day.stops || []).map((s) => `
                  <div class="timeline-meta" style="margin-top:4px">
                    <strong>${esc(s.slot)}</strong> (${esc(s.recommended_window)}) — ${esc(s.place_name)}
                    ${Number.isFinite(s.match_score) ? `<span class="badge" style="margin-left:6px">Match ${esc(s.match_score)}/100</span>` : ''}
                  </div>
                `).join('')}
              </div>
            </div>
          `).join('')}
        </div>
      </div>
    `;
  }

  function renderCuratedPlaces(result, icon) {
    const gems = result?.curated_places || [];
    if (!gems.length) return '';
    return `
      <div class="card card-pad" style="margin-top:14px">
        <div class="eyebrow">NoSQL Place Intelligence</div>
        <h3 style="margin:5px 0 12px">Curated Local Places & Hidden Gems</h3>
        <div class="grid" style="gap:10px">
          ${gems.slice(0, 6).map((g) => `
            <div class="result-card" style="margin:0">
              <div style="display:flex;justify-content:space-between;gap:8px;align-items:center">
                <strong>${esc(g.name)}</strong>
                ${Number.isFinite(g.match_score) ? `<span class="badge">Match ${esc(g.match_score)}/100</span>` : ''}
              </div>
              <div class="small-muted">${esc(g.destination)} · ${esc(g.best_window || 'Morning')} · ${esc(g.vibe || 'explore')}</div>
              <p style="margin:6px 0 0">${esc(g.description)}</p>
            </div>
          `).join('')}
        </div>
      </div>
    `;
  }

  function renderScoreBadge(item) {
    if (!Number.isFinite(item.match_score)) return '';
    const b = item.score_breakdown || {};
    const factors = [
      ['interest_fit', 'Interest'],
      ['season_fit', 'Season'],
      ['budget_fit', 'Budget'],
      ['group_fit', 'Capacity'],
    ];
    return `
      <div style="display:flex;gap:6px;flex-wrap:wrap;margin:6px 0">
        <span class="badge">Match ${esc(item.match_score)}/100</span>
        ${factors.filter(([key]) => Number.isFinite(b[key]))
          .map(([key, label]) => `<span class="tag">${label} ${esc(b[key])}</span>`).join('')}
      </div>
    `;
  }

  const mfe = {
    title: 'AI Place Recommendation Agents',
    route: 'concierge',
    version: '1.1.0',
    renderPipeline: renderAgentPipeline,
    renderDayPlan,
    renderCuratedPlaces,
    renderScoreBadge,
    render(ctx) {
      return renderAgentPipeline(ctx?.aiLastResult) + renderDayPlan(ctx?.aiLastResult);
    },
  };

  global.TripSyncPlacesMFE = mfe;
  global.TripSyncMFE?.register('places-ai-mfe', mfe);
})(typeof window !== 'undefined' ? window : globalThis);
