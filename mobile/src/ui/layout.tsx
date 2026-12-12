import React, { memo, ReactNode } from 'react';
import { Platform, ScrollView, StyleSheet, Text, View, useWindowDimensions } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

export const palette = {
  canvas: '#f09781',
  grid: '#ffd7c1',
  ink: '#211915',
  muted: '#594038',
  paper: '#fff1db',
  surface: '#fffaf0',
  accent: '#942a23',
  border: '#e0beab',
  yellow: '#ffe050',
  mint: '#d5efd9',
  lavender: '#e6e3fe',
  danger: '#862822',
} as const;

export function useWorkspaceLayout() {
  const { width, height, fontScale } = useWindowDimensions();
  const insets = useSafeAreaInsets();
  const available = width - insets.left - insets.right;
  const railWidth = available >= 1080 ? 194 : 162;
  const rail = available >= 720 && available / fontScale >= 550;
  const readableWidth = (available - (rail ? railWidth : 0)) / fontScale;
  return {
    rail,
    railWidth,
    stackedTabs: available / fontScale < 380,
    roomyCards: readableWidth >= 660,
    gutter: readableWidth >= 720 ? 28 : readableWidth >= 440 ? 20 : 14,
    short: height - insets.top - insets.bottom < 500,
  };
}

export const GridBackdrop = memo(function GridBackdrop() {
  const { width, height } = useWindowDimensions();
  const spacing = 60;
  return <View pointerEvents="none" accessible={false} style={StyleSheet.absoluteFill}>
    {Array.from({ length: Math.ceil(width / spacing) }, (_, n) => (
      <View key={`x${n}`} style={[styles.gridColumn, { left: n * spacing }]} />
    ))}
    {Array.from({ length: Math.ceil(height / spacing) }, (_, n) => (
      <View key={`y${n}`} style={[styles.gridRow, { top: n * spacing }]} />
    ))}
  </View>;
});

export function ScreenScroll({ children, centered = false, maxWidth = 1040 }: {
  children: ReactNode;
  centered?: boolean;
  maxWidth?: number;
}) {
  const { gutter, short } = useWorkspaceLayout();
  return <ScrollView
    style={styles.scroll}
    contentContainerStyle={[styles.scrollContainer, {
      paddingHorizontal: gutter,
      paddingVertical: short ? 12 : gutter,
    }, centered && styles.centered]}
    keyboardShouldPersistTaps="handled"
    keyboardDismissMode={Platform.OS === 'ios' ? 'interactive' : 'on-drag'}
  >
    <View style={[styles.content, { maxWidth }]}>{children}</View>
  </ScrollView>;
}

export function ScreenHeading({ kicker, title, description, action }: {
  kicker: string;
  title: string;
  description?: string;
  action?: ReactNode;
}) {
  return <View style={[uiStyles.panel, styles.heading]}>
    <View style={styles.headingCopy}>
      <Text style={styles.kicker}>{kicker}</Text>
      <Text accessibilityRole="header" style={styles.title}>{title}</Text>
      {description ? <Text style={uiStyles.secondaryText}>{description}</Text> : null}
    </View>
    {action ?? null}
  </View>;
}

export const uiStyles = StyleSheet.create({
  panel: { minWidth: 0, borderWidth: 1, borderColor: palette.ink, borderRadius: 14, padding: 14, backgroundColor: palette.paper, gap: 9 },
  card: { minWidth: 0, borderWidth: 1, borderColor: palette.ink, borderRadius: 12, padding: 14, backgroundColor: palette.surface, gap: 5 },
  cards: { flexDirection: 'row', flexWrap: 'wrap', gap: 12 },
  halfCard: { flexBasis: '47%', flexGrow: 1 },
  fullCard: { width: '100%' },
  action: { minHeight: 48, maxWidth: '100%', justifyContent: 'center', alignItems: 'center', paddingHorizontal: 12, paddingVertical: 8, backgroundColor: palette.yellow, borderWidth: 1, borderRadius: 18, borderColor: palette.ink },
  actionText: { color: palette.ink, fontSize: 14, fontWeight: '800', textAlign: 'center' },
  primaryText: { color: palette.ink, fontSize: 15, fontWeight: '800', flexShrink: 1 },
  secondaryText: { color: palette.muted, fontSize: 14, flexShrink: 1 },
  error: { color: palette.danger, fontSize: 14 },
  input: { width: '100%', minHeight: 48, padding: 10, color: palette.ink, backgroundColor: palette.surface, borderWidth: 1, borderColor: palette.ink, borderRadius: 10, fontSize: 16 },
  row: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: 8 },
});

const styles = StyleSheet.create({
  scroll: { flex: 1, minWidth: 0 },
  scrollContainer: { flexGrow: 1, alignItems: 'center' },
  centered: { justifyContent: 'center' },
  content: { gap: 12, width: '100%', minWidth: 0 },
  heading: { flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between', alignItems: 'center' },
  headingCopy: { flexShrink: 1, minWidth: 0, gap: 4 },
  kicker: { color: palette.accent, fontSize: 11, letterSpacing: 1.3, fontWeight: '800' },
  title: { color: palette.ink, fontSize: 25, fontWeight: '800' },
  gridColumn: { position: 'absolute', top: 0, bottom: 0, width: 1, backgroundColor: palette.grid },
  gridRow: { position: 'absolute', left: 0, right: 0, height: 1, backgroundColor: palette.grid },
});
