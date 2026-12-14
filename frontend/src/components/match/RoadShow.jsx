import React, { useCallback, useEffect, useState } from 'react';
import { toast } from 'sonner';
import { Loader2, Route } from 'lucide-react';
import { Input } from '../ui/input';
import { Textarea } from '../ui/textarea';
import { call } from './api';
import { useCheckoutReturn } from './Seeker';

const STATUS = { paid: 'Paid · being scheduled', scheduled: 'Scheduled', completed: 'Completed', canceled: 'Canceled' };
const fmt = (n) => `$${Number(n).toLocaleString('en-US', { maximumFractionDigits: 2 })}`;

export const RoadShow = () => {
  const [info, setInfo] = useState(null);
  const [mine, setMine] = useState([]);
  const [f, setF] = useState({ cities: '', preferred_start: '', notes: '' });
  const [busy, setBusy] = useState(false);
  const load = useCallback(() => Promise.all([call('/roadshow'), call('/roadshow/mine')]).then(([i, m]) => { setInfo(i); setMine(m.bookings); }).catch(() => {}), []);
  useEffect(() => { load(); }, [load]);
  useCheckoutReturn('roadshow_session', '/roadshow/status', load, 'Road Show booked — we will be in touch to schedule it');

  const book = async (e) => {
    e.preventDefault();
    setBusy(true);
    try { const d = await call('/roadshow/checkout', 'POST', { ...f, origin_url: window.location.origin }); window.location.href = d.checkout_url; }
    catch (err) { toast.error(err.message); setBusy(false); }
  };
  if (!info) return null;
  return (
    <section className="border border-white/15 p-6 sm:p-8 mt-8" data-testid="roadshow-section">
      <p className="flex items-center gap-2 text-[10px] uppercase tracking-[0.4em] text-zinc-500"><Route size={12} />Additional service</p>
      <div className="flex flex-wrap items-baseline justify-between gap-3 mt-3">
        <h2 className="text-2xl font-bold">Road Show</h2>
        <span className="font-mono text-lg" data-testid="roadshow-price">{info.price_usd ? fmt(info.price_usd) : 'Pricing coming soon'}</span>
      </div>
      <p className="text-zinc-400 text-sm mt-2 max-w-2xl" data-testid="roadshow-description">{info.description}</p>
      <form onSubmit={book} className="grid sm:grid-cols-2 gap-4 mt-6">
        <Input value={f.cities} onChange={(e) => setF({ ...f, cities: e.target.value })} placeholder="Cities (e.g. New York, London, Lagos)" required minLength={2}
          className="rounded-none bg-black border-white/20" data-testid="roadshow-cities-input" />
        <Input type="date" value={f.preferred_start} onChange={(e) => setF({ ...f, preferred_start: e.target.value })} required
          className="rounded-none bg-black border-white/20" data-testid="roadshow-date-input" />
        <Textarea value={f.notes} onChange={(e) => setF({ ...f, notes: e.target.value })} placeholder="Anything we should know (investor focus, languages, timing)" rows={3}
          className="rounded-none bg-black border-white/20 sm:col-span-2" data-testid="roadshow-notes-input" />
        <button type="submit" disabled={busy || !info.price_usd} data-testid="roadshow-book-btn"
          className="bg-white text-black px-6 h-11 text-[11px] uppercase tracking-[0.25em] font-semibold hover:bg-zinc-200 disabled:opacity-30 flex items-center justify-center gap-2 sm:w-fit">
          {busy && <Loader2 className="w-4 h-4 animate-spin" />}{info.price_usd ? `Book & pay ${fmt(info.price_usd)}` : 'Booking opens soon'}
        </button>
      </form>
      {mine.length > 0 && (
        <div className="mt-6 border-t border-white/10 pt-4 space-y-2" data-testid="roadshow-my-bookings">
          {mine.map((b) => (
            <div key={b.booking_id} className="flex flex-wrap justify-between gap-2 text-sm" data-testid={`roadshow-booking-${b.booking_id}`}>
              <span>{b.cities} · from {b.preferred_start}</span>
              <span className="font-mono text-xs text-zinc-400">{STATUS[b.status]}{b.schedule_note ? ` — ${b.schedule_note}` : ''}</span>
            </div>
          ))}
        </div>
      )}
    </section>
  );
};

export const RoadShowAdmin = () => {
  const [s, setS] = useState(null);
  const [list, setList] = useState([]);
  const load = useCallback(() => Promise.all([call('/roadshow'), call('/roadshow/admin/bookings')]).then(([i, b]) => { setS({ price_usd: i.price_usd || '', description: i.description }); setList(b.bookings); }).catch(() => {}), []);
  useEffect(() => { load(); }, [load]);
  const save = async () => {
    try { await call('/roadshow/admin/settings', 'PUT', { price_usd: s.price_usd ? Number(s.price_usd) : null, description: s.description }); toast.success('Road Show settings saved'); load(); }
    catch (e) { toast.error(e.message); }
  };
  const update = async (id, status) => {
    const note = status === 'scheduled' ? window.prompt('Schedule details shared with the company (dates, cities):') || '' : '';
    try { await call(`/roadshow/admin/bookings/${id}`, 'POST', { status, schedule_note: note }); load(); } catch (e) { toast.error(e.message); }
  };
  if (!s) return null;
  return (
    <section className="border border-white/15 p-6 mb-8" data-testid="roadshow-admin">
      <h3 className="text-lg font-bold">Road Show</h3>
      <div className="grid sm:grid-cols-[12rem_1fr_auto] gap-3 mt-4">
        <Input type="number" min="1" value={s.price_usd} onChange={(e) => setS({ ...s, price_usd: e.target.value })} placeholder="Price (USD)"
          className="rounded-none bg-black border-white/20 font-mono" data-testid="roadshow-admin-price" />
        <Input value={s.description} onChange={(e) => setS({ ...s, description: e.target.value })} className="rounded-none bg-black border-white/20" data-testid="roadshow-admin-description" />
        <button type="button" onClick={save} className="bg-white text-black px-5 h-10 text-[11px] uppercase tracking-[0.2em] font-semibold" data-testid="roadshow-admin-save">Save</button>
      </div>
      <div className="mt-5 space-y-2">
        {list.length === 0 && <p className="text-xs text-zinc-500">No paid Road Show bookings yet.</p>}
        {list.map((b) => (
          <div key={b.booking_id} className="flex flex-wrap items-center gap-3 border border-white/10 px-3 py-2 text-xs" data-testid={`roadshow-admin-booking-${b.booking_id}`}>
            <span className="text-white">{b.company}</span><span className="text-zinc-400">{b.cities} · from {b.preferred_start} · {fmt(b.amount)}</span>
            <span className="font-mono">{STATUS[b.status]}</span>
            <span className="ml-auto flex gap-2">
              {['scheduled', 'completed', 'canceled'].filter((x) => x !== b.status).map((x) => (
                <button key={x} type="button" onClick={() => update(b.booking_id, x)} className="underline text-zinc-300 hover:text-white" data-testid={`roadshow-admin-${x}-${b.booking_id}`}>Mark {x}</button>
              ))}
            </span>
          </div>
        ))}
      </div>
    </section>
  );
};
