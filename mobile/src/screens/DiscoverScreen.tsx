import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { bffClient } from '../api/bffClient';
import { ScreenHeading, ScreenScroll, uiStyles, useWorkspaceLayout } from '../ui/layout';

interface DestinationItem {
  slug: string;
  name: string;
  state: string;
  category: string;
  best_season: string;
  budget_range: string;
}

export function DiscoverScreen() {
  const [places, setPlaces] = useState<DestinationItem[]>([]);
  const { roomyCards } = useWorkspaceLayout();

  useEffect(() => {
    bffClient
      .request<DestinationItem[]>('/api/v1/destinations')
      .then(setPlaces)
      .catch(() => setPlaces([]));
  }, []);

  return (
    <ScreenScroll>
      <ScreenHeading kicker="Postcards from India" title="Discover Places" />
      <View style={uiStyles.cards}>
        {places.map((p) => (
          <View key={p.slug} style={[uiStyles.card, roomyCards ? uiStyles.halfCard : uiStyles.fullCard]}>
            <Text accessibilityRole="header" style={uiStyles.primaryText}>{p.name}, {p.state}</Text>
            <Text style={uiStyles.secondaryText}>{p.category} · Best: {p.best_season}</Text>
            <Text style={uiStyles.secondaryText}>Indicative range: {p.budget_range}</Text>
          </View>
        ))}
      </View>
    </ScreenScroll>
  );
}
