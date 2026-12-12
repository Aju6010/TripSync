import React, { useState } from 'react';
import { KeyboardAvoidingView, Platform, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from 'react-native';
import { SafeAreaProvider, SafeAreaView, initialWindowMetrics } from 'react-native-safe-area-context';
import { StatusBar } from 'expo-status-bar';
import { bffClient } from './src/api/bffClient';
import { PlaceAgentsScreen } from './src/screens/PlaceAgentsScreen';
import { TripsScreen } from './src/screens/TripsScreen';
import { DiscoverScreen } from './src/screens/DiscoverScreen';
import { ObservabilityScreen } from './src/screens/ObservabilityScreen';
import { OfflineCopies, VaultScreen } from './src/screens/VaultScreen';
import { RemindersScreen } from './src/screens/RemindersScreen';
import { Action } from './src/screens/TripWorkspace';
import { GridBackdrop, palette, ScreenScroll, uiStyles, useWorkspaceLayout } from './src/ui/layout';

const TABS = [
  ['agents', 'AI Places'],
  ['trips', 'Trips'],
  ['discover', 'Discover'],
  ['vault', 'Vault'],
  ['reminders', 'Reminders'],
  ['ops', 'Ops'],
] as const;
type Tab = (typeof TABS)[number][0];

export default function App() {
  return <SafeAreaProvider initialMetrics={initialWindowMetrics}><TripSync /></SafeAreaProvider>;
}

function TripSync() {
  const [user, setUser] = useState<{ id: number; name: string; role: string } | null>(null);
  const [tab, setTab] = useState<Tab>('agents');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [offline, setOffline] = useState(false);
  const [signingIn, setSigningIn] = useState(false);
  const { rail, railWidth, stackedTabs } = useWorkspaceLayout();

  async function signIn() {
    if (signingIn) return;
    setSigningIn(true);
    setError('');
    try {
      const res = await bffClient.login(email.trim(), password);
      setUser(res.user);
      setPassword('');
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'Unable to connect to TripSync.');
    } finally {
      setSigningIn(false);
    }
  }

  async function signOut() {
    let message = '';
    try {
      await bffClient.request('/api/v1/auth/logout', { method: 'POST' });
    } catch {
      message = 'Signed out on this device. The server did not confirm session revocation.';
    }
    bffClient.setToken('');
    setError(message);
    setTab('agents');
    setUser(null);
  }

  const tabButtons = TABS.filter(([key]) => key !== 'ops' || user?.role === 'admin').map(([key, label]) => (
    <Pressable
      key={key}
      accessibilityRole="tab"
      accessibilityState={{ selected: tab === key }}
      style={[
        styles.tabButton,
        rail ? styles.railButton : stackedTabs ? styles.stackedButton : styles.bottomButton,
        tab === key && styles.activeTab,
      ]}
      onPress={() => setTab(key)}
    >
      <Text style={[styles.tabText, tab === key && styles.activeTabText]}>{label}</Text>
    </Pressable>
  ));

  return <SafeAreaView style={styles.shell}>
    <StatusBar style="dark" />
    <GridBackdrop />
    {!user ? (
      <KeyboardAvoidingView style={styles.body} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
        <ScreenScroll centered maxWidth={520}>
          {offline ? <View style={uiStyles.panel}>
            <Action label="Back to sign in" onPress={() => setOffline(false)} />
            <OfflineCopies />
          </View> : <View style={styles.signInCard}>
            <Text accessibilityRole="header" style={styles.brand}>Trip<Text style={styles.brandAccent}>Sync.</Text></Text>
            <Text style={uiStyles.secondaryText}>Good trips start with a shared plan.</Text>
            <TextInput
              style={uiStyles.input}
              accessibilityLabel="Email address"
              keyboardType="email-address"
              autoComplete="email"
              autoCapitalize="none"
              autoCorrect={false}
              placeholder="Email address"
              placeholderTextColor={palette.muted}
              value={email}
              onChangeText={setEmail}
            />
            <TextInput
              style={uiStyles.input}
              accessibilityLabel="Password"
              autoComplete="current-password"
              placeholder="Password"
              placeholderTextColor={palette.muted}
              value={password}
              onChangeText={setPassword}
              onSubmitEditing={signIn}
              returnKeyType="go"
              secureTextEntry
            />
            <Action label={signingIn ? 'Signing in…' : 'Sign in'} disabled={signingIn} onPress={signIn} />
            {!!error && <Text accessibilityRole="alert" style={uiStyles.error}>{error}</Text>}
            <Action label="Open offline vault" onPress={() => setOffline(true)} />
          </View>}
        </ScreenScroll>
      </KeyboardAvoidingView>
    ) : <>
      <View style={styles.header}>
        <Text style={styles.headerBrand}>Trip<Text style={styles.brandAccent}>Sync.</Text></Text>
        <Text style={styles.headerUser}>{user.name}</Text>
        <Action label="Sign out" onPress={signOut} />
      </View>
      <View style={[styles.workspace, rail && styles.wideWorkspace]}>
        <View style={rail ? [styles.rail, { width: railWidth }] : styles.bottomBar}>
          {rail ? <ScrollView contentContainerStyle={styles.railNav}>
            <View accessibilityRole="tablist" style={styles.railNav}>{tabButtons}</View>
          </ScrollView> : <View accessibilityRole="tablist" style={styles.bottomNav}>{tabButtons}</View>}
        </View>
        <View style={styles.body}>
          {tab === 'agents' && <PlaceAgentsScreen />}
          {tab === 'trips' && <TripsScreen userId={user.id} />}
          {tab === 'discover' && <DiscoverScreen />}
          {tab === 'vault' && <VaultScreen />}
          {tab === 'reminders' && <RemindersScreen />}
          {tab === 'ops' && user.role === 'admin' && <ObservabilityScreen />}
        </View>
      </View>
    </>}
  </SafeAreaView>;
}

const styles = StyleSheet.create({
  shell: { flex: 1, backgroundColor: palette.canvas },
  signInCard: {
    backgroundColor: palette.paper,
    borderWidth: 2,
    borderColor: palette.ink,
    borderRadius: 16,
    gap: 12,
    padding: 19,
  },
  brand: { fontSize: 35, fontWeight: '900', color: palette.ink },
  brandAccent: { color: palette.accent },
  header: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: 8,
    paddingHorizontal: 14,
    paddingVertical: 6,
    borderBottomWidth: 1,
    borderBottomColor: palette.ink,
    backgroundColor: palette.paper,
  },
  headerBrand: { fontSize: 19, fontWeight: '900', color: palette.ink },
  headerUser: { flexShrink: 1, color: palette.muted, fontSize: 14, fontWeight: '700' },
  workspace: { flex: 1, minHeight: 0, flexDirection: 'column-reverse' },
  wideWorkspace: { flexDirection: 'row' },
  body: { flex: 1, minWidth: 0, minHeight: 0 },
  rail: { flexShrink: 0, padding: 10, backgroundColor: palette.paper, borderEndColor: palette.ink, borderEndWidth: 1 },
  railNav: { gap: 6 },
  bottomBar: { padding: 5, backgroundColor: palette.paper, borderTopWidth: 1, borderTopColor: palette.ink },
  bottomNav: { flexDirection: 'row', flexWrap: 'wrap', gap: 3 },
  tabButton: { minWidth: 0, minHeight: 48, justifyContent: 'center', paddingVertical: 6, paddingHorizontal: 5, borderWidth: 1, borderColor: 'transparent', borderRadius: 9 },
  railButton: { paddingHorizontal: 12 },
  bottomButton: { flexGrow: 1, flexBasis: 0, alignItems: 'center' },
  stackedButton: { flexGrow: 1, flexBasis: '28%', alignItems: 'center' },
  activeTab: { borderColor: palette.ink, backgroundColor: palette.yellow },
  tabText: { fontSize: 12, color: palette.muted, fontWeight: '700', textAlign: 'center' },
  activeTabText: { color: palette.ink, fontWeight: '800' },
});
