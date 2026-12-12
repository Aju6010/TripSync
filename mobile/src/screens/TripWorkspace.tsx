import React, { useCallback, useEffect, useState } from 'react';
import { Pressable, StyleSheet, Text, TextInput, View } from 'react-native';
import { bffClient } from '../api/bffClient';
import { palette, uiStyles } from '../ui/layout';

export function Action({ label, onPress, disabled = false }: { label: string; onPress: () => void; disabled?: boolean }) {
  return <Pressable accessibilityRole="button" accessibilityState={{ disabled }} disabled={disabled} onPress={onPress}
    style={({ pressed }) => [uiStyles.action, styles.button, (disabled || pressed) && styles.dimmed]}>
    <Text style={uiStyles.actionText}>{label}</Text>
  </Pressable>;
}

export function Field({ label, value, set, secure = false }: { label: string; value: string; set: (s: string) => void; secure?: boolean }) {
  return <View style={styles.field}><Text style={uiStyles.secondaryText}>{label}</Text><TextInput accessibilityLabel={label} style={uiStyles.input} value={value} secureTextEntry={secure} onChangeText={set} /></View>;
}

interface TripDetail {
  itinerary: { id: number; day: number; time: string; title: string; location: string; votes: number[] }[];
  members: { user_id: number | null; name: string; interest: string; workspace_access: boolean }[];
  expenses: { id: number; title: string; amount: number; currency: string; base_amount_inr: number | null }[];
}

interface Balances {
  balances: { member_id: number; name: string; net: number }[];
  suggested_settlements: { from_user_id: number; from_name: string; to_user_id: number; to_name: string; amount: number }[];
  unconverted_expenses: object[];
}

interface ReferenceRate { rate: number; source: string; date: string; }

export function TripWorkspace({ tripId, userId }: { tripId: number; userId: number }) {
  const path = `/api/v1/trips/${tripId}`;
  const [trip, setTrip] = useState<TripDetail>();
  const [balances, setBalances] = useState<Balances>();
  const [title, setTitle] = useState('');
  const [day, setDay] = useState('1');
  const [time, setTime] = useState('');
  const [reminderItem, selectReminder] = useState<number>();
  const [reminderTime, setReminderTime] = useState('');
  const [expense, setExpense] = useState('');
  const [amount, setAmount] = useState('');
  const [currency, setCurrency] = useState('INR');
  const [rate, setRate] = useState('1');
  const [reference, setReference] = useState<ReferenceRate>();
  const [participants, setParticipants] = useState([userId]);
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState('');

  const load = useCallback(async () => {
    const [detail, summary] = await Promise.all([
      bffClient.request<TripDetail>(path),
      bffClient.request<Balances>(`${path}/expenses/balances`),
    ]);
    setTrip(detail);
    setBalances(summary);
  }, [path]);

  useEffect(() => { load().catch(error => setStatus(error.message)); }, [load]);

  async function run(task: () => Promise<void>) {
    if (busy) return;
    setBusy(true);
    setStatus('');
    try { await task(); } catch (error) { setStatus((error as Error).message); }
    finally { setBusy(false); }
  }

  return <View style={styles.stack}>
    <Text style={styles.title}>Shared itinerary</Text>
    <Action label="Refresh itinerary and costs" disabled={busy} onPress={() => run(load)} />
    {trip?.itinerary.map(item => <View key={item.id} style={styles.box}>
      <Text>Day {item.day} {item.time} · {item.title}</Text>
      {!!item.location && <Text>{item.location}</Text>}
      <Action label={`${item.votes.includes(userId) ? 'Remove vote' : 'Vote'} (${item.votes.length})`} disabled={busy} onPress={() => run(async () => {
        await bffClient.send(`${path}/itinerary/${item.id}/vote`, {});
        await load();
      })} />
      <Action label="Schedule group reminder" onPress={() => { selectReminder(item.id); setReminderTime(''); }} />
      {reminderItem === item.id && <>
        <Field label="Date & time with timezone (e.g. 2027-01-20T09:30+05:30)" value={reminderTime} set={setReminderTime} />
        <Action label="Save reminder" disabled={busy || !reminderTime} onPress={() => run(async () => {
          await bffClient.send(`${path}/itinerary/${item.id}/reminders`, { remind_at: reminderTime.trim() });
          selectReminder(undefined);
          setStatus('Group reminder scheduled.');
        })} />
      </>}
    </View>)}
    <Field label="New activity or booking" value={title} set={setTitle} />
    <Field label="Trip day" value={day} set={setDay} />
    <Field label="Time (HH:MM, optional)" value={time} set={setTime} />
    <Action label="Add to itinerary" disabled={busy || !title.trim()} onPress={() => run(async () => {
      if (!/^\d+$/.test(day) || Number(day) < 1 || Number(day) > 60) throw new Error('Enter a day from 1 to 60.');
      if (time && !/^([01]\d|2[0-3]):[0-5]\d$/.test(time)) throw new Error('Enter time as HH:MM.');
      await bffClient.send(`${path}/itinerary`, { title: title.trim(), day: Number(day), time });
      setTitle('');
      await load();
    })} />
    <Text style={styles.title}>Shared expenses</Text>
    {trip?.expenses.map(row => <Text key={row.id}>{row.title}: {row.currency} {row.amount.toFixed(2)}{row.currency !== 'INR' ? ` · ${row.base_amount_inr === null ? 'Needs FX review' : `INR ${row.base_amount_inr.toFixed(2)}`}` : ''}</Text>)}
    <Field label="New expense" value={expense} set={setExpense} />
    <Field label="Receipt amount" value={amount} set={setAmount} />
    <View style={styles.actions}>{['INR', 'USD', 'EUR', 'GBP'].map(code => <Action key={code} disabled={busy} label={currency === code ? `${code} selected` : code} onPress={() => { setCurrency(code); setRate(code === 'INR' ? '1' : ''); setReference(undefined); }} />)}</View>
    {currency !== 'INR' && <>
      <Field label="INR per unit (use your receipt rate)" value={rate} set={value => { setRate(value); setReference(undefined); }} />
      <Action label="Fetch dated reference rate" disabled={busy} onPress={() => run(async () => {
        const quote = await bffClient.request<ReferenceRate>(`/api/v1/fx/reference?base=${currency}`);
        setRate(String(quote.rate));
        setReference(quote);
      })} />
      {reference && <Text>{reference.source}, {reference.date}. Your bank or receipt rate may differ.</Text>}
    </>}
    <Text>Split equally with</Text>
    <View style={styles.actions}>{trip?.members.map(member => {
      const id = member.user_id;
      return id === null || !member.workspace_access ? null : <Action key={id} label={`${participants.includes(id) ? '✓ ' : ''}${member.name}`} onPress={() => {
        setParticipants(current => current.includes(id) ? current.filter(value => value !== id) : [...current, id]);
      }} />;
    })}</View>
    <Action label="Record expense paid by me" disabled={busy || !expense.trim() || !participants.length || !trip} onPress={() => run(async () => {
      if (!Number.isFinite(Number(amount)) || Number(amount) <= 0 || !Number.isFinite(Number(rate)) || Number(rate) <= 0) throw new Error('Enter a positive amount and conversion rate.');
      await bffClient.send(`${path}/expenses`, {
        title: expense.trim(), amount: Number(amount), currency, exchange_rate_to_inr: Number(rate), participants,
        exchange_rate_source: reference?.source,
        exchange_rate_date: reference?.date,
      });
      setExpense('');
      setAmount('');
      await load();
    })} />
    {balances?.balances.map(row => <Text key={row.member_id}>{row.name}: INR {row.net.toFixed(2)}</Text>)}
    {balances?.suggested_settlements.map(row => <Text key={`${row.from_user_id}:${row.to_user_id}`}>Suggested: {row.from_name} pays {row.to_name} INR {row.amount.toFixed(2)}</Text>)}
    {!!balances?.unconverted_expenses.length && <Text>Some receipts without a saved rate are excluded. Review before settling.</Text>}
    <Text>TripSync records amounts and suggestions. It does not move money.</Text>
    {!!status && <Text accessibilityRole="alert">{status}</Text>}
  </View>;
}

const styles = StyleSheet.create({
  stack: { gap: 10, paddingVertical: 12 },
  title: { fontSize: 18, fontWeight: '800', color: palette.ink },
  box: { padding: 10, backgroundColor: palette.paper, borderColor: palette.border, borderWidth: 1, borderRadius: 8, gap: 6 },
  actions: { flexDirection: 'row', flexWrap: 'wrap', gap: 6 },
  field: { gap: 4 },
  button: { alignSelf: 'flex-start' },
  dimmed: { opacity: 0.65 },
});
