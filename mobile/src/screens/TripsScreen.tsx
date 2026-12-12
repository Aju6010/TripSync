import React, { useEffect, useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { bffClient } from '../api/bffClient';
import { palette, ScreenHeading, ScreenScroll, uiStyles } from '../ui/layout';
import { Action, TripWorkspace } from './TripWorkspace';

interface TripSummary {
  id: number;
  name: string;
  destination: string;
  status: string;
  budget_pp: number;
  workspace_access: boolean;
  my_interest: string | null;
}

export function TripsScreen({ userId }: { userId: number }) {
  const [trips, setTrips] = useState<TripSummary[]>([]);
  const [error, setError] = useState('');
  const [selected, setSelected] = useState<number>();

  async function loadTrips() {
    setError('');
    try {
      const data = await bffClient.graphql<{ trips: TripSummary[] }>(
        'query { trips { id name destination status budget_pp workspace_access my_interest } }'
      );
      setTrips(data.trips || []);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Failed to load trips via GraphQL BFF.');
    }
  }

  useEffect(() => {
    loadTrips();
  }, []);

  return (
    <ScreenScroll>
      <ScreenHeading kicker="Group planning" title="Shared Trips" action={<Action label="Refresh" onPress={loadTrips} />} />

      {!!error && <Text accessibilityRole="alert" style={uiStyles.error}>{error}</Text>}

      {trips.map((t) => (
        <View key={t.id} style={uiStyles.card}>
          <View style={[uiStyles.row, styles.tripHeading]}>
            <Text accessibilityRole="header" style={uiStyles.primaryText}>{t.name}</Text>
            <Text style={styles.badge}>{t.status}</Text>
          </View>
          <Text style={uiStyles.secondaryText}>
            {t.destination || 'Destination open'} · ₹{t.budget_pp}/person
          </Text>
          {t.workspace_access ? <>
            <Action label={selected===t.id?'Close workspace':'Open itinerary and expenses'} onPress={() => setSelected(selected===t.id?undefined:t.id)} />
            {selected===t.id && <TripWorkspace tripId={t.id} userId={userId} />}
          </> : <Text style={uiStyles.secondaryText}>Use the organiser’s invitation link in the web app to join.</Text>}
        </View>
      ))}
    </ScreenScroll>
  );
}

const styles = StyleSheet.create({
  tripHeading: { justifyContent: 'space-between' },
  badge: { backgroundColor: palette.mint, color: palette.ink, paddingHorizontal: 8, paddingVertical: 3, borderRadius: 8, fontSize: 12, fontWeight: '700' },
});
