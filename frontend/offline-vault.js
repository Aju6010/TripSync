/* Explicit, per-device offline copies protected with a passphrase-derived AES-GCM key. */
(function initOfflineVault(global) {
  const DB_NAME = 'tripsync-offline-vault-v1';
  const STORE_NAME = 'encrypted-files';
  const encoder = new TextEncoder();
  const decoder = new TextDecoder();

  function openDb() {
    return new Promise((resolve, reject) => {
      const request = indexedDB.open(DB_NAME, 1);
      request.onupgradeneeded = () => request.result.createObjectStore(STORE_NAME, { keyPath: 'id' });
      request.onsuccess = () => resolve(request.result);
      request.onerror = () => reject(request.error || new Error('Could not open the offline vault.'));
    });
  }

  async function transact(mode, operation) {
    const db = await openDb();
    return new Promise((resolve, reject) => {
      const tx = db.transaction(STORE_NAME, mode);
      const store = tx.objectStore(STORE_NAME);
      let result;
      try {
        result = operation(store);
      } catch (error) {
        db.close();
        reject(error);
        return;
      }
      tx.oncomplete = () => { db.close(); resolve(result?.result); };
      tx.onerror = () => { db.close(); reject(tx.error || new Error('Offline vault operation failed.')); };
      tx.onabort = () => { db.close(); reject(tx.error || new Error('Offline vault operation was cancelled.')); };
    });
  }

  function toBase64(bytes) {
    const view = new Uint8Array(bytes);
    let binary = '';
    for (let offset = 0; offset < view.length; offset += 0x8000) {
      binary += String.fromCharCode(...view.subarray(offset, offset + 0x8000));
    }
    return btoa(binary);
  }
  const fromBase64 = text => Uint8Array.from(atob(text), character => character.charCodeAt(0));

  async function deriveKey(passphrase, salt) {
    const material = await crypto.subtle.importKey('raw', encoder.encode(passphrase), 'PBKDF2', false, ['deriveKey']);
    return crypto.subtle.deriveKey(
      { name: 'PBKDF2', salt, iterations: 310000, hash: 'SHA-256' },
      material,
      { name: 'AES-GCM', length: 256 },
      false,
      ['encrypt', 'decrypt'],
    );
  }

  function requestPassphrase(confirm = false) {
    const passphrase = global.prompt(confirm
      ? 'Create an offline-vault passphrase (at least 12 characters). Keep it safe; TripSync cannot recover it.'
      : 'Enter the offline-vault passphrase for this device.');
    if (passphrase === null) return '';
    if (passphrase.length < 12) throw new Error('Use an offline-vault passphrase with at least 12 characters.');
    if (confirm && passphrase !== global.prompt('Enter the same passphrase again to confirm.')) {
      throw new Error('The passphrases did not match.');
    }
    return passphrase;
  }

  async function save(id, token, filename = 'trip-document') {
    if (!global.crypto?.subtle || !global.indexedDB) throw new Error('Encrypted offline storage is unavailable in this browser.');
    const passphrase = requestPassphrase(true);
    if (!passphrase) return false;
    const response = await fetch(`/api/v1/documents/${encodeURIComponent(id)}/download`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    if (!response.ok) throw new Error('You no longer have access to download this file.');
    const file = await response.blob();
    const metadata = encoder.encode(JSON.stringify({
      filename: filename || 'trip-document',
      media_type: file.type || 'application/octet-stream',
    }));
    const content = new Uint8Array(await file.arrayBuffer());
    const packet = new Uint8Array(4 + metadata.length + content.length);
    new DataView(packet.buffer).setUint32(0, metadata.length);
    packet.set(metadata, 4);
    packet.set(content, 4 + metadata.length);
    const salt = crypto.getRandomValues(new Uint8Array(16));
    const iv = crypto.getRandomValues(new Uint8Array(12));
    const key = await deriveKey(passphrase, salt);
    const ciphertext = await crypto.subtle.encrypt({ name: 'AES-GCM', iv }, key, packet);
    await transact('readwrite', store => store.put({
      id: String(id),
      salt: toBase64(salt),
      iv: toBase64(iv),
      ciphertext: toBase64(ciphertext),
      saved_at: new Date().toISOString(),
    }));
    return true;
  }

  async function open(id) {
    const record = await transact('readonly', store => store.get(String(id)));
    if (!record) throw new Error('No encrypted offline copy was found on this device.');
    const passphrase = requestPassphrase(false);
    if (!passphrase) return false;
    try {
      const key = await deriveKey(passphrase, fromBase64(record.salt));
      const plaintext = new Uint8Array(await crypto.subtle.decrypt(
        { name: 'AES-GCM', iv: fromBase64(record.iv) },
        key,
        fromBase64(record.ciphertext),
      ));
      const headerLength = new DataView(plaintext.buffer, plaintext.byteOffset, plaintext.byteLength).getUint32(0);
      const metadata = JSON.parse(decoder.decode(plaintext.slice(4, 4 + headerLength)));
      const blob = new Blob([plaintext.slice(4 + headerLength)], { type: metadata.media_type });
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = metadata.filename || 'trip-document';
      link.click();
      URL.revokeObjectURL(url);
      return true;
    } catch {
      throw new Error('Could not unlock this copy. Check the passphrase; the file has not been changed.');
    }
  }

  async function remove(id) {
    await transact('readwrite', store => store.delete(String(id)));
    return true;
  }

  async function list() {
    const records = await transact('readonly', store => store.getAll());
    return records || [];
  }

  async function isSaved(id) {
    const record = await transact('readonly', store => store.get(String(id)));
    return Boolean(record);
  }

  global.TripSyncOffline = { save, open, remove, list, isSaved };
})(typeof window !== 'undefined' ? window : globalThis);
