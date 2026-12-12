import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { bffClient } from '../api/bffClient';
import { ScreenHeading, ScreenScroll, uiStyles, useWorkspaceLayout } from '../ui/layout';
import { Action } from './TripWorkspace';

interface ObsSummary {
  requests: { total: number; errors_5xx: number; p95_ms: number };
  cache: { backend: string; hits: number; misses: number; hit_rate_pct: number };
  nosql: { backend: string; total_documents: number };
  events: { backend: string; published_total: number };
  alerts: Array<{ id: string; severity: string; status: string; message: string }>;
}

export function ObservabilityScreen() {
  const [data, setData] = useState<ObsSummary | null>(null);
  const { roomyCards } = useWorkspaceLayout();
  const cardStyle = [uiStyles.card, roomyCards ? uiStyles.halfCard : uiStyles.fullCard];

  async function load() {
    try {
      setData(await bffClient.request<ObsSummary>('/api/v1/system/observability'));
    } catch {
      setData(null);
    }
  }

  useEffect(() => {
    load();
  }, []);

  return (
    <ScreenScroll>
      <ScreenHeading kicker="Platform operations" title="System Observability" action={<Action label="Refresh" onPress={load} />} />

      {data && (
        <View style={uiStyles.cards}>
          <View style={cardStyle}>
            <Text style={uiStyles.primaryText}>BFF Requests & Latency</Text>
            <Text style={uiStyles.secondaryText}>
              Total: {data.requests.total} · 5xx: {data.requests.errors_5xx} · p95: {data.requests.p95_ms} ms
            </Text>
          </View>
          <View style={cardStyle}>
            <Text style={uiStyles.primaryText}>Cache ({data.cache.backend})</Text>
            <Text style={uiStyles.secondaryText}>
              Hit Rate: {data.cache.hit_rate_pct}% ({data.cache.hits} hits / {data.cache.misses} misses)
            </Text>
          </View>
          <View style={cardStyle}>
            <Text style={uiStyles.primaryText}>Polyglot NoSQL ({data.nosql.backend})</Text>
            <Text style={uiStyles.secondaryText}>Stored Documents: {data.nosql.total_documents}</Text>
          </View>
          <View style={cardStyle}>
            <Text style={uiStyles.primaryText}>CDC Event Stream ({data.events.backend})</Text>
            <Text style={uiStyles.secondaryText}>Published Events: {data.events.published_total}</Text>
          </View>
          {data.alerts.map((a) => (
            <View key={a.id} style={cardStyle}>
              <Text style={uiStyles.primaryText}>{a.id} ({a.severity})</Text>
              <Text style={uiStyles.secondaryText}>{a.message}</Text>
            </View>
          ))}
        </View>
      )}
    </ScreenScroll>
  );
}

