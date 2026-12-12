(function initOfflinePage(global) {
  const esc = value => String(value ?? '').replace(/[&<>"']/g, character => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
  }[character]));
  const list = document.querySelector('#offline-files');
  const status = document.querySelector('#offline-error');

  async function render() {
    try {
      const rows = await global.TripSyncOffline.list();
      list.innerHTML = rows.length
        ? rows.map(row => `<article class="result-card"><strong>Encrypted file · ID ${esc(row.id)}</strong><div class="small-muted">Saved ${esc(new Date(row.saved_at).toLocaleString())}</div><div class="utility-actions"><button class="button small" data-offline-open="${esc(row.id)}">Unlock &amp; download</button><button class="button danger-soft small" data-offline-remove="${esc(row.id)}">Forget this copy</button></div></article>`).join('')
        : '<div class="empty-state"><div><h3>No offline copies yet</h3><p>While online, open Documents in TripSync and choose “Save encrypted offline” for a file.</p></div></div>';
    } catch {
      list.innerHTML = '<p class="small-muted">This browser could not open its local encrypted vault.</p>';
    }
  }

  document.addEventListener('click', async event => {
    const button = event.target.closest('[data-offline-open],[data-offline-remove]');
    if (!button) return;
    const id = button.dataset.offlineOpen || button.dataset.offlineRemove;
    status.textContent = '';
    try {
      if (button.dataset.offlineOpen) await global.TripSyncOffline.open(id);
      else if (global.confirm('Forget the encrypted copy stored on this device?')) await global.TripSyncOffline.remove(id);
      await render();
    } catch (error) {
      status.textContent = error instanceof Error ? error.message : 'The offline vault action failed.';
    }
  });

  render();
})(typeof window !== 'undefined' ? window : globalThis);
