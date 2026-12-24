import React, { useEffect, useState } from 'react';
import { toast } from 'sonner';
import { call } from '../gm/common';
import { inp } from '../svc/Shell';

const DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
const hourLabel = (h) => (h === 24 ? 'Midnight' : new Date(2026, 0, 1, h).toLocaleTimeString([], { hour: 'numeric' }));

export const BookingSettings = () => {
  const [c, setC] = useState(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => { call('/buyer-finder/booking-settings').then(setC).catch((e) => toast.error(e.message)); }, []);
  if (!c) return null;
  const set = (k, v) => setC({ ...c, [k]: v });
  const toggleDay = (i) => set('weekdays', c.weekdays.includes(i) ? c.weekdays.filter((d) => d !== i) : [...c.weekdays, i]);
  const save = () => {
    setBusy(true);
    const { timezones, upcoming_holidays: _u, ...body } = c;
    call('/buyer-finder/booking-settings', 'PUT', body).then((r) => { setC({ ...c, ...r }); toast.success('Booking hours saved'); }).catch((e) => toast.error(e.message)).finally(() => setBusy(false));
  };
  const label = 'block text-[10px] uppercase tracking-[0.25em] text-zinc-500 mb-1';
  return (
    <div className="border border-white/15 p-6 space-y-5 max-w-3xl" data-testid="bf-booking-settings">
      <div>
        <p className="text-white text-lg">Booking page</p>
        <p className="text-sm text-zinc-400 mt-1">The hours buyers can pick from on your booking link. Busy times on your Google Calendar are always hidden.</p>
      </div>
      <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <label><span className={label}>From</span><select value={c.start_hour} onChange={(e) => set('start_hour', Number(e.target.value))} className={inp} data-testid="bf-booking-start">{Array.from({ length: 24 }, (_, h) => <option key={h} value={h}>{hourLabel(h)}</option>)}</select></label>
        <label><span className={label}>Until</span><select value={c.end_hour} onChange={(e) => set('end_hour', Number(e.target.value))} className={inp} data-testid="bf-booking-end">{Array.from({ length: 24 }, (_, i) => i + 1).map((h) => <option key={h} value={h}>{hourLabel(h)}</option>)}</select></label>
        <label><span className={label}>Meeting length</span><select value={c.duration_min} onChange={(e) => set('duration_min', Number(e.target.value))} className={inp} data-testid="bf-booking-duration">{[15, 20, 30, 45, 60, 90].map((m) => <option key={m} value={m}>{m} min</option>)}</select></label>
        <label><span className={label}>Days ahead</span><select value={c.days_ahead} onChange={(e) => set('days_ahead', Number(e.target.value))} className={inp} data-testid="bf-booking-days-ahead">{[7, 14, 21, 30, 45, 60].map((d) => <option key={d} value={d}>{d} days</option>)}</select></label>
      </div>
      <label className="block"><span className={label}>Time zone</span><select value={c.timezone} onChange={(e) => set('timezone', e.target.value)} className={inp} data-testid="bf-booking-timezone">{c.timezones.map((z) => <option key={z}>{z}</option>)}</select></label>
      <div>
        <span className={label}>Days</span>
        <div className="flex flex-wrap gap-2">{DAYS.map((d, i) => <button key={d} type="button" onClick={() => toggleDay(i)} className={`h-9 px-3 text-xs border transition-colors ${c.weekdays.includes(i) ? 'bg-white text-black border-white' : 'border-white/20 text-zinc-400'}`} data-testid={`bf-booking-day-${i}`}>{d}</button>)}</div>
      </div>
      <label className="flex items-start gap-3 text-sm text-zinc-300">
        <input type="checkbox" checked={c.block_us_holidays} onChange={(e) => set('block_us_holidays', e.target.checked)} className="mt-1" data-testid="bf-booking-holidays" />
        <span>Hide US federal holidays<span className="block text-xs text-zinc-500 mt-1" data-testid="bf-booking-next-holidays">Next: {c.upcoming_holidays.map((h) => `${h.name} (${new Date(`${h.date}T12:00:00`).toLocaleDateString([], { month: 'short', day: 'numeric' })})`).join(' · ')}</span></span>
      </label>
      <button type="button" onClick={save} disabled={busy || !c.weekdays.length} className="bg-white text-black h-11 px-8 text-[11px] uppercase tracking-[0.3em] font-semibold disabled:opacity-50" data-testid="bf-booking-save">{busy ? 'Saving…' : 'Save booking hours'}</button>
    </div>
  );
};
