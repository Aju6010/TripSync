import { gcm } from '@noble/ciphers/aes';
import { pbkdf2Async } from '@noble/hashes/pbkdf2';
import { sha256 } from '@noble/hashes/sha256';
import { base64 } from '@scure/base';
import { getRandomBytesAsync } from 'expo-crypto';
import * as fs from 'expo-file-system';
import { fetch as expoFetch } from 'expo/fetch';
import * as Sharing from 'expo-sharing';
import { Platform } from 'react-native';
import { BFF_BASE_URL, bffClient } from './bffClient';

const vault = () => {
  if (!fs.documentDirectory) throw new Error('Native vault storage is unavailable.');
  return `${fs.documentDirectory}tripsync-vault/`;
};

const types: Record<string, string> = { 'application/pdf': 'pdf', 'image/jpeg': 'jpg', 'image/png': 'png', 'image/webp': 'webp' };
const maxBytes = 10 * 1024 * 1024;
const keyFor = (passphrase: string, salt: Uint8Array) => pbkdf2Async(sha256, passphrase, salt, { c: 310000, dkLen: 32 });

export async function listOffline() {
  if (!(await fs.getInfoAsync(vault())).exists) return [];
  return (await fs.readDirectoryAsync(vault())).filter(name => /^[a-f0-9]{32}\.enc$/.test(name));
}

export async function forgetOffline(file: string) {
  if (!/^[a-f0-9]{32}\.enc$/.test(file)) throw new Error('Invalid offline file.');
  await fs.deleteAsync(vault() + file, { idempotent: true });
}

async function download(id: number) {
  const request = Platform.OS === 'web' ? fetch : expoFetch;
  const response = await request(`${BFF_BASE_URL}/api/v1/documents/${id}/download`, {
    headers: { Authorization: `Bearer ${bffClient.getToken()}` },
  });
  if (!response.ok) throw new Error('The file is unavailable or you no longer have permission.');
  const type = response.headers.get('Content-Type') || '';
  const bytes = new Uint8Array(await response.arrayBuffer());
  if (!types[type] || bytes.length > maxBytes) throw new Error('Unsupported document type or size.');
  return { type, bytes };
}

export async function saveOffline(id: number, passphrase: string) {
  if (passphrase.length < 12) throw new Error('Use a passphrase with at least 12 characters.');
  const { type, bytes } = await download(id);
  const salt = await getRandomBytesAsync(16);
  const nonce = await getRandomBytesAsync(12);
  const typeMarker = new TextEncoder().encode(`${type}\n`);
  const packet = new Uint8Array(typeMarker.length + bytes.length);
  packet.set(typeMarker);
  packet.set(bytes, typeMarker.length);
  const ciphertext = gcm(await keyFor(passphrase, salt), nonce).encrypt(packet);
  const file = Array.from(await getRandomBytesAsync(16), byte => byte.toString(16).padStart(2, '0')).join('') + '.enc';
  if (!(await fs.getInfoAsync(vault())).exists) await fs.makeDirectoryAsync(vault(), { intermediates: true });
  await fs.writeAsStringAsync(vault() + file, JSON.stringify({ salt: base64.encode(salt), nonce: base64.encode(nonce), ciphertext: base64.encode(ciphertext) }));
}

async function openNative(type: string, bytes: Uint8Array) {
  if (!fs.cacheDirectory || !types[type] || !(await Sharing.isAvailableAsync())) throw new Error('File sharing is not available on this device.');
  const directory = `${fs.cacheDirectory}tripsync-${Date.now()}/`;
  const uri = `${directory}trip-document.${types[type]}`;
  await fs.makeDirectoryAsync(directory, { intermediates: true });
  try {
    await fs.writeAsStringAsync(uri, base64.encode(bytes), { encoding: fs.EncodingType.Base64 });
    await Sharing.shareAsync(uri, { mimeType: type });
  } finally {
    await fs.deleteAsync(directory, { idempotent: true });
  }
}

export async function openOffline(file: string, passphrase: string) {
  if (!/^[a-f0-9]{32}\.enc$/.test(file)) throw new Error('Invalid offline file.');
  let packet: Uint8Array;
  try {
    const { salt, nonce, ciphertext } = JSON.parse(await fs.readAsStringAsync(vault() + file));
    packet = gcm(await keyFor(passphrase, base64.decode(salt)), base64.decode(nonce)).decrypt(base64.decode(ciphertext));
  } catch {
    throw new Error('Could not unlock this copy. Check your passphrase.');
  }
  const boundary = packet.indexOf(10);
  const type = new TextDecoder().decode(packet.subarray(0, boundary));
  await openNative(type, packet.subarray(boundary + 1));
}

export async function downloadDocument(id: number, filename: string) {
  const { type, bytes } = await download(id);
  if (Platform.OS !== 'web') return openNative(type, bytes);
  const url = URL.createObjectURL(new Blob([bytes.slice().buffer as ArrayBuffer], { type }));
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
