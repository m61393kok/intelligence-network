import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Radio, Play, Volume2, VolumeX } from 'lucide-react';
import AIAvatar from '../components/AIAvatar';
import { MarketTicker } from '../components/MarketTicker';
import { Shell } from '../components/svc/Shell';
import { useAuth } from '../App';
import { LiveChat } from '../components/live/LiveChat';
import { call } from '../components/gm/common';

const RelayAdmin = () => {
  const [r, setR] = useState(null);
  const load = () => call('/live/youtube').then(setR).catch(() => {});
  useEffect(() => { load(); const id = setInterval(load, 15000); return () => clearInterval(id); }, []);
  if (!r) return null;
  const act = (a) => call(`/live/youtube/${a}`, 'POST').then(setR).catch((e) => setR({ ...r, error: e.message }));
  return (
    <section className="mt-12 border border-white/20 p-5 text-sm space-y-3" data-testid="live-youtube-admin">
      <p className="text-[10px] uppercase tracking-[0.3em] text-zinc-400">Admin · YouTube Live relay</p>
      <p data-testid="live-youtube-status">Status: <b>{r.status}</b>{r.since ? ` since ${new Date(r.since).toLocaleString()}` : ''}{r.error ? ` · ${r.error}` : ''}</p>
      {!r.key_configured && <p className="text-zinc-400">Add your YouTube stream key (YouTube Studio → Go live → Stream) to send this channel to YouTube Live around the clock.</p>}
      {r.key_configured && (r.wanted
        ? <button type="button" onClick={() => act('stop')} className="h-9 px-4 border border-white/30 text-[11px] uppercase tracking-[0.2em]" data-testid="live-youtube-stop">Stop YouTube Live</button>
        : <button type="button" onClick={() => act('start')} className="h-9 px-4 bg-white text-black text-[11px] uppercase tracking-[0.2em]" data-testid="live-youtube-start">Start YouTube Live</button>)}
    </section>
  );
};

const BASE = process.env.REACT_APP_BACKEND_URL;
const HOSTS = [
  { name: 'Alex Mercer', role: 'Strategic Analyst', imageUrl: 'https://images.unsplash.com/photo-1507003211169-0a1dd7228f2d?w=400&h=400&fit=crop&crop=face' },
  { name: 'Sophie Kade', role: 'Provocative Analyst', imageUrl: 'https://images.unsplash.com/photo-1494790108377-be9c29b29330?w=400&h=400&fit=crop&crop=face' },
];
const mmss = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;

export default function Live() {
  const { user } = useAuth();
  const [d, setD] = useState(null);
  const [joined, setJoined] = useState(false);
  const [muted, setMuted] = useState(false);
  const [t, setT] = useState(0);
  const audio = useRef(null);
  const fetchedAt = useRef(0);
  const load = useCallback(() => fetch(`${BASE}/api/public/live`).then((r) => r.json()).then((j) => { fetchedAt.current = Date.now(); setD(j); return j; }), []);
  useEffect(() => { load(); }, [load]);
  const sync = useCallback((j) => {
    const a = audio.current;
    if (!a || !j?.on_air) return;
    const offset = j.now.offset + (Date.now() - fetchedAt.current) / 1000;
    if (!a.src.endsWith(j.now.audio_url)) a.src = `${BASE}${j.now.audio_url}`;
    const go = () => { a.currentTime = Math.min(offset, j.now.duration_seconds - 0.5); a.play().catch(() => setJoined(false)); };
    if (a.readyState >= 1) go(); else a.addEventListener('loadedmetadata', go, { once: true });
  }, []);
  const join = () => { setJoined(true); load().then(sync); };
  useEffect(() => {
    const id = setInterval(() => {
      if (!d?.on_air) return;
      const live = joined && audio.current && !audio.current.paused ? audio.current.currentTime : d.now.offset + (Date.now() - fetchedAt.current) / 1000;
      setT(live);
      if (live >= d.now.duration_seconds - 0.25) load().then((j) => joined && sync(j));
    }, 250);
    return () => clearInterval(id);
  }, [d, joined, load, sync]);
  const line = d?.on_air ? d.now.lines.find((l) => t >= l.start && t < l.end) || d.now.lines[d.now.lines.length - 1] : null;
  const speaking = joined && line ? line.speaker : null;
  return (
    <Shell testid="live-page">
      <audio ref={audio} muted={muted} onEnded={() => load().then(sync)} preload="none" />
      <div className="flex items-center gap-3">
        <span className={`flex items-center gap-2 px-3 h-8 text-[11px] uppercase tracking-[0.3em] font-semibold ${d?.on_air ? 'bg-white text-black' : 'border border-white/30 text-zinc-400'}`} data-testid="live-on-air">
          <span className={`w-2 h-2 rounded-full ${d?.on_air ? 'bg-black animate-pulse' : 'bg-zinc-500'}`} />{d?.on_air ? 'On air · 24/7' : 'Off air'}
        </span>
        <span className="font-mono text-[11px] text-zinc-500">WST Live · Alex Mercer & Sophie Kade</span>
      </div>
      <h1 className="text-4xl sm:text-5xl lg:text-6xl font-bold tracking-tight mt-6 max-w-4xl" data-testid="live-title">{d?.on_air ? d.now.title : 'WST Live'}</h1>
      {d && !d.on_air && <p className="text-zinc-400 mt-6" data-testid="live-off">The channel starts as soon as the first episode is published.</p>}
      {d?.on_air && (
        <>
          <div className="grid lg:grid-cols-[1fr_22rem] gap-4 mt-10">
          <div className="relative border border-white/15 bg-zinc-950 overflow-hidden" data-testid="live-stage">
            <div className="grid grid-cols-2 gap-6 p-8 sm:p-14 place-items-center">
              {HOSTS.map((h) => <div key={h.name} className={`transition-opacity duration-500 ${speaking && speaking !== h.name ? 'opacity-50' : 'opacity-100'}`} data-testid={`live-host-${h.name.split(' ')[0].toLowerCase()}`}><AIAvatar {...h} isActive={speaking === h.name} isSpeaking={speaking === h.name} size="lg" /></div>)}
            </div>
            <div className="border-t border-white/10 px-6 py-5 min-h-[6rem]" data-testid="live-caption">
              {line && <p className="text-sm sm:text-base"><span className="font-semibold text-white">{line.speaker}:</span> <span className="text-zinc-300">{line.text}</span></p>}
            </div>
            <div className="h-1 bg-white/10"><div className="h-1 bg-white transition-[width] duration-200" style={{ width: `${Math.min(100, (t / d.now.duration_seconds) * 100)}%` }} /></div>
            {!joined && (
              <button type="button" onClick={join} className="absolute inset-0 bg-black/60 backdrop-blur-sm flex flex-col items-center justify-center gap-4 hover:bg-black/50 transition-colors" data-testid="live-join">
                <span className="w-20 h-20 rounded-full bg-white text-black flex items-center justify-center"><Play className="w-8 h-8 ml-1" /></span>
                <span className="text-[11px] uppercase tracking-[0.35em]">Join the live broadcast</span>
              </button>
            )}
          </div>
          <LiveChat />
          </div>
          <div className="flex flex-wrap items-center gap-4 mt-4 text-xs text-zinc-500">
            <span className="font-mono" data-testid="live-clock">{mmss(t)} / {mmss(d.now.duration_seconds)}</span>
            {joined && <button type="button" onClick={() => setMuted(!muted)} className="flex items-center gap-1 underline" data-testid="live-mute">{muted ? <VolumeX className="w-3 h-3" /> : <Volume2 className="w-3 h-3" />}{muted ? 'Unmute' : 'Mute'}</button>}
            <span>Everyone watching hears the same moment. {d.episodes_in_rotation} episodes in rotation; new briefings join automatically.</span>
          </div>
          <div className="mt-10 -mx-6"><MarketTicker /></div>
          <section className="mt-12" data-testid="live-up-next">
            <p className="text-[10px] uppercase tracking-[0.3em] text-zinc-500 mb-3 flex items-center gap-2"><Radio className="w-3 h-3" />Up next</p>
            {d.up_next.map((e, i) => <p key={e.episode_id} className="py-3 border-b border-white/10 text-sm flex justify-between gap-4" data-testid={`live-next-${i}`}><span>{e.title}</span><span className="font-mono text-zinc-500">{mmss(e.duration_seconds)}</span></p>)}
          </section>
        </>
      )}
      {user?.is_admin && <RelayAdmin />}
    </Shell>
  );
}
