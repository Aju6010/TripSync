/* TripSync Micro Frontend (MFE) Host Loader, Error Boundary & Cross-MFE Event Bus */
(function initTripSyncMFE(global) {
  const registry = new Map();
  const listeners = new Map();
  let manifestCache = null;

  function register(name, remote) {
    registry.set(name, { name, status: 'registered', ...remote });
    emit('mfe:registered', { name });
  }

  function on(event, handler) {
    if (!listeners.has(event)) listeners.set(event, new Set());
    listeners.get(event).add(handler);
    return () => listeners.get(event)?.delete(handler);
  }

  function emit(event, payload) {
    const set = listeners.get(event);
    if (!set) return;
    for (const handler of set) {
      try {
        handler(payload);
      } catch (err) {
        console.warn('[TripSyncMFE] Event handler error:', err);
      }
    }
  }

  async function loadManifest() {
    if (manifestCache) return manifestCache;
    try {
      const res = await fetch('/assets/mfe/mfe-manifest.json');
      if (res.ok) manifestCache = await res.json();
    } catch (_) {}
    return manifestCache || { shell: 'TripSync MFE Host', remotes: [] };
  }

  function renderWithBoundary(name, renderFn, ctx) {
    const remote = registry.get(name);
    if (!remote && typeof renderFn !== 'function') {
      return `<div class="callout red">MFE remote "${String(name)}" is not mounted.</div>`;
    }
    try {
      const fn = typeof renderFn === 'function' ? renderFn : remote.render;
      return fn(ctx);
    } catch (err) {
      console.error(`[TripSyncMFE] Isolated error boundary caught failure in ${name}:`, err);
      return `<div class="callout red"><strong>MFE Error Boundary (${String(name)})</strong>: Module recovered safely (${String(err?.message || err)}).</div>`;
    }
  }

  function listRemotes() {
    return Array.from(registry.values()).map(({ name, title, route, version, status }) => ({
      name, title, route, version: version || '1.1.0', status,
    }));
  }

  global.TripSyncMFE = {
    register,
    on,
    emit,
    loadManifest,
    renderWithBoundary,
    listRemotes,
  };
})(typeof window !== 'undefined' ? window : globalThis);
