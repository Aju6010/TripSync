import React, { useState } from 'react';
import {
  ActivityIndicator,
  StyleSheet,
  Text,
  TextInput,
  TouchableOpacity,
  View,
} from 'react-native';
import { bffClient, PlaceRecommendationResponse } from '../api/bffClient';
import { palette, ScreenHeading, ScreenScroll, uiStyles, useWorkspaceLayout } from '../ui/layout';

const SAMPLE_PROMPTS = [
  'Find a private pool villa in Munnar for 6 people under ₹8,000 per night',
  'Suggest a 3-day trip in January for two people interested in tea and hiking',
  'Recommend nature and coffee places in Coorg for 4 friends in November',
];

export function PlaceAgentsScreen() {
  const [message, setMessage] = useState(SAMPLE_PROMPTS[0]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [result, setResult] = useState<PlaceRecommendationResponse | null>(null);
  const { roomyCards } = useWorkspaceLayout();
  const resultCard = [uiStyles.card, roomyCards ? uiStyles.halfCard : uiStyles.fullCard];

  async function runAgents() {
    if (!message.trim()) return;
    setLoading(true);
    setError('');
    try {
      const res = await bffClient.runPlaceAgents(message.trim());
      setResult(res);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Unable to reach AI Place Agents.');
    } finally {
      setLoading(false);
    }
  }

  return (
    <ScreenScroll>
      <ScreenHeading kicker="Explore together" title="AI Place Recommendations"
        description="Describe where you want to go, your group size, budget and interests." />

      <View style={uiStyles.panel}>
        <View style={styles.chips}>
          {SAMPLE_PROMPTS.map((p) => (
            <TouchableOpacity accessibilityRole="button" key={p} style={styles.chip} onPress={() => setMessage(p)}>
              <Text style={styles.chipText}>{p}</Text>
            </TouchableOpacity>
          ))}
        </View>

        <TextInput
          accessibilityLabel="Describe your trip"
          style={[uiStyles.input, styles.message]}
          value={message}
          onChangeText={setMessage}
          multiline
          placeholder="Describe your trip..."
          placeholderTextColor={palette.muted}
        />

        <TouchableOpacity accessibilityRole="button" accessibilityState={{ disabled: loading, busy: loading }}
          style={uiStyles.action} onPress={runAgents} disabled={loading}>
          {loading ? <ActivityIndicator color={palette.ink} /> : <Text style={uiStyles.actionText}>Run AI Place Agents</Text>}
        </TouchableOpacity>

        {!!error && <Text accessibilityRole="alert" style={uiStyles.error}>{error}</Text>}
      </View>

      {result && (
        <View style={styles.section}>
          <View style={uiStyles.row}>
            <Text style={styles.badge}>Run {result.run_id}</Text>
            <Text style={styles.badge}>
              {result.cache_hit ? 'Cache HIT' : 'Cache MISS'} ({result.cache_backend})
            </Text>
          </View>
          {result.scoring_provider ? <Text style={uiStyles.secondaryText}>Ranking: {result.scoring_provider}</Text> : null}

          <View style={uiStyles.card}>
            <Text style={uiStyles.primaryText}>Grounded Summary ({result.provider})</Text>
            <Text style={uiStyles.secondaryText}>{result.explanation}</Text>
          </View>

          <Text style={styles.sectionTitle}>Agent Pipeline Execution</Text>
          <View style={uiStyles.cards}>
            {result.agent_traces.map((t, i) => (
              <View key={t.agent} style={resultCard}>
                <Text style={uiStyles.primaryText}>0{i + 1}. {t.agent} · {t.duration_ms} ms</Text>
                <Text style={uiStyles.secondaryText}>{t.role}</Text>
                <Text style={uiStyles.secondaryText}>{t.summary}</Text>
              </View>
            ))}
          </View>

          <Text style={styles.sectionTitle}>Top Scored Place Matches</Text>
          <View style={uiStyles.cards}>
            {result.recommendations.slice(0, 6).map((item) => (
              <View key={item.recommendation_id} style={resultCard}>
                <View style={uiStyles.row}>
                  <Text style={uiStyles.primaryText}>{item.name}</Text>
                  {typeof item.match_score === 'number' ? <Text style={styles.score}>{item.match_score}/100 match</Text> : null}
                </View>
                <Text style={uiStyles.secondaryText}>{item.recommendation_type} · {item.destination || item.state || 'India'}</Text>
                <Text style={uiStyles.secondaryText}>{(item.match_reasons || []).join(' · ')}</Text>
              </View>
            ))}
          </View>

          {result.day_plan.length > 0 && (
            <>
              <Text style={styles.sectionTitle}>Synthesized Day-by-Day Plan</Text>
              {result.day_plan.map((d) => (
                <View key={d.day} style={uiStyles.card}>
                  <Text style={uiStyles.primaryText}>Day {d.day} · Base: {d.base_stay}</Text>
                  {d.stops.map((s) => (
                    <Text key={`${d.day}-${s.slot}`} style={uiStyles.secondaryText}>
                      • {s.slot} ({s.recommended_window}): {s.place_name}{typeof s.match_score === 'number' ? ` (${s.match_score}/100)` : ''}
                    </Text>
                  ))}
                </View>
              ))}
            </>
          )}
        </View>
      )}
    </ScreenScroll>
  );
}

const styles = StyleSheet.create({
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: 6 },
  chip: { justifyContent: 'center', minHeight: 44, maxWidth: '100%', backgroundColor: palette.lavender, paddingHorizontal: 10, paddingVertical: 6, borderRadius: 14 },
  chipText: { fontSize: 13, color: palette.ink, fontWeight: '700' },
  message: { minHeight: 80, textAlignVertical: 'top' },
  section: { gap: 10 },
  sectionTitle: { fontSize: 16, fontWeight: '800', color: palette.ink, marginTop: 6 },
  badge: {
    backgroundColor: palette.lavender,
    color: palette.ink,
    fontSize: 12,
    fontWeight: '700',
    paddingHorizontal: 8,
    paddingVertical: 3,
    borderRadius: 8,
  },
  score: {
    backgroundColor: palette.mint,
    color: palette.ink,
    fontSize: 12,
    fontWeight: '700',
    paddingHorizontal: 8,
    paddingVertical: 2,
    borderRadius: 8,
  },
});
