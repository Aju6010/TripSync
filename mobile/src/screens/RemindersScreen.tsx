import React, { useEffect, useState } from 'react';
import { Platform, Text, View } from 'react-native';
import { bffClient } from '../api/bffClient';
import { ScreenHeading, ScreenScroll, uiStyles } from '../ui/layout';
import { Action } from './TripWorkspace';

export function RemindersScreen() {
  const [rows, setRows] = useState<{ id: number; title: string; body: string; read: boolean }[]>([]);
  const [status, setStatus] = useState('');
  const [busy, setBusy] = useState(false);
  const projectId = process.env.EXPO_PUBLIC_EAS_PROJECT_ID;
  async function load() { setRows(await bffClient.request('/api/v1/notifications')); }
  async function act(work: () => Promise<void>) {
    if (busy) return;
    setBusy(true);
    setStatus('');
    try { await work(); } catch (error) { setStatus((error as Error).message); }
    finally { setBusy(false); }
  }
  async function setPush(enabled: boolean) {
    if (!projectId) throw new Error('This mobile build has no EAS project ID. In-app reminders still work.');
    if (enabled && !(await bffClient.request<{ enabled: boolean }>('/api/v1/notifications/push/status')).enabled) {
      throw new Error('Push is not enabled on the server. In-app reminders still work.');
    }
    const notifications = await import('expo-notifications');
    if (enabled) {
      if (Platform.OS === 'android') {
        await notifications.setNotificationChannelAsync('default', { name: 'Trip reminders', importance: notifications.AndroidImportance.DEFAULT });
      }
      const previous = await notifications.getPermissionsAsync();
      if (!previous.granted && !(await notifications.requestPermissionsAsync()).granted) {
        throw new Error('Notification permission was not granted. In-app reminders still work.');
      }
    }
    const { data: token } = await notifications.getExpoPushTokenAsync({ projectId });
    await bffClient.send('/api/v1/notifications/push/device', { token }, enabled ? 'PUT' : 'DELETE');
    setStatus(enabled ? 'This device is registered for reminder push.' : 'Push registration removed for this device.');
  }
  useEffect(() => { load().catch(error => setStatus(error.message)); }, []);
  return <ScreenScroll>
    <ScreenHeading kicker="Trip updates" title="Notifications & reminders"
      action={<Action label="Refresh notifications" disabled={busy} onPress={() => act(load)} />} />
    {Platform.OS !== 'web' && <View style={[uiStyles.panel, uiStyles.row]}>
      <Action label="Enable push on this device" disabled={busy} onPress={() => act(() => setPush(true))} />
      <Action label="Disable push on this device" disabled={busy} onPress={() => act(() => setPush(false))} />
    </View>}
    {!!status && <Text accessibilityRole="alert" style={uiStyles.error}>{status}</Text>}
    {rows.map(row => <View key={row.id} style={uiStyles.card}>
      <Text style={row.read ? uiStyles.secondaryText : uiStyles.primaryText}>{row.title}</Text>
      <Text style={uiStyles.secondaryText}>{row.body}</Text>
      {!row.read && <Action label="Mark as read" disabled={busy} onPress={() => act(async () => {
        await bffClient.request(`/api/v1/notifications/${row.id}/read`, { method: 'PATCH' });
        await load();
      })} />}
    </View>)}
    {!rows.length && <View style={uiStyles.card}><Text>No notifications yet.</Text></View>}
  </ScreenScroll>;
}
