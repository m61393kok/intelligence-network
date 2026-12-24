import React, { useEffect, useMemo, useState } from 'react';
import { useParams } from 'react-router-dom';
import { CalendarCheck, Loader2 } from 'lucide-react';

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;
const inp = 'w-full bg-black border border-white/20 h-11 px-3 text-white placeholder:text-zinc-600 focus:border-white outline-none';
const fmtDay = (iso) => new Date(iso).toLocaleDateString([], { weekday: 'short', month: 'short', day: 'numeric' });
const fmtTime = (iso) => new Date(iso).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' });

export default function BookMeeting() {
  const { token } = useParams();
  const [d, setD] = useState(null);
  const [err, setErr] = useState('');
  const [pick, setPick] = useState('');
  const [f, setF] = useState({ name: '', email: '', note: '' });
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(null);
  const load = () => fetch(`${API}/public/booking/${token}`).then(async (r) => { const j = await r.json(); if (!r.ok) throw new Error(j.detail); setD(j); }).catch((e) => setErr(e.message || 'This link is not available'));
  useEffect(() => { load(); }, [token]); // eslint-disable-line react-hooks/exhaustive-deps
  const days = useMemo(() => {
    const g = {};
    (d?.slots || []).forEach((s) => { const k = new Date(s).toDateString(); (g[k] = g[k] || []).push(s); });
    return Object.values(g);
  }, [d]);
  const [day, setDay] = useState(0);
  const book = (e) => {
    e.preventDefault();
    setBusy(true);
    setErr('');
    fetch(`${API}/public/booking/${token}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ...f, start: pick }) })
      .then(async (r) => { const j = await r.json(); if (!r.ok) throw new Error(typeof j.detail === 'string' ? j.detail : 'Please check your details'); setDone(j); })
      .catch((e2) => { setErr(e2.message); setPick(''); load(); }).finally(() => setBusy(false));
  };
  const booked = done || d?.booked;
  return (
    <div className="min-h-screen bg-black text-white px-6 py-16" data-testid="book-page">
      <div className="max-w-3xl mx-auto">
        <p className="text-[10px] uppercase tracking-[0.4em] text-zinc-500">Wall Street Terminal</p>
        <h1 className="text-4xl sm:text-5xl font-bold tracking-tight mt-4">Book a call{d ? ` with ${d.company}` : ''}</h1>
        {d && !booked && <p className="text-zinc-400 mt-4">{d.duration_min}-minute video call. Times shown in your time zone.</p>}
        {err && <p className="mt-6 border border-white/30 p-3 text-sm" data-testid="book-error">{err}</p>}
        {!d && !err && <Loader2 className="w-6 h-6 animate-spin mt-10" />}
        {booked && (
          <div className="mt-10 border border-white/20 p-6" data-testid="book-confirmed">
            <CalendarCheck className="w-6 h-6" />
            <p className="text-2xl font-semibold mt-4">You're booked for {fmtDay(booked.start)} at {fmtTime(booked.start)}</p>
            <p className="text-zinc-400 mt-2">A calendar invite with the video link is on its way to your inbox.</p>
            {booked.meet_link && <a href={booked.meet_link} className="inline-block mt-4 underline" data-testid="book-meet-link">{booked.meet_link}</a>}
          </div>
        )}
        {d && !booked && (
          <>
            {!days.length && <p className="mt-10 text-zinc-400" data-testid="book-no-slots">No open times in the next two weeks — please reply to the email and we'll find one.</p>}
            <div className="flex gap-2 overflow-x-auto mt-10 pb-2" data-testid="book-days">
              {days.map((slots, i) => <button key={slots[0]} type="button" onClick={() => { setDay(i); setPick(''); }} className={`px-4 h-12 shrink-0 text-sm border transition-colors ${i === day ? 'bg-white text-black border-white' : 'border-white/20 text-zinc-300 hover:border-white'}`} data-testid={`book-day-${i}`}>{fmtDay(slots[0])}</button>)}
            </div>
            <div className="grid grid-cols-3 sm:grid-cols-5 gap-2 mt-4" data-testid="book-slots">
              {(days[day] || []).map((s) => <button key={s} type="button" onClick={() => setPick(s)} className={`h-11 text-sm border transition-colors ${pick === s ? 'bg-white text-black border-white' : 'border-white/20 hover:border-white'}`} data-testid={`book-slot-${s}`}>{fmtTime(s)}</button>)}
            </div>
            {pick && (
              <form onSubmit={book} className="mt-8 grid sm:grid-cols-2 gap-3" data-testid="book-form">
                <p className="sm:col-span-2 text-sm text-zinc-300">{fmtDay(pick)} at {fmtTime(pick)}</p>
                <input required minLength={2} value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} placeholder="Your name" className={inp} data-testid="book-name" />
                <input required type="email" value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} placeholder="Your email" className={inp} data-testid="book-email" />
                <textarea rows={3} value={f.note} onChange={(e) => setF({ ...f, note: e.target.value })} placeholder="Anything we should prepare? (optional)" className={`${inp} h-auto py-2 sm:col-span-2`} data-testid="book-note" />
                <button type="submit" disabled={busy} className="sm:col-span-2 bg-white text-black h-12 text-[11px] uppercase tracking-[0.3em] font-semibold disabled:opacity-50" data-testid="book-submit">{busy ? 'Booking…' : 'Confirm booking'}</button>
              </form>
            )}
          </>
        )}
      </div>
    </div>
  );
}
