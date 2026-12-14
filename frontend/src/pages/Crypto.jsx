import React, { useEffect, useRef, useState } from 'react';
import { Play, Pause } from 'lucide-react';
import DashboardLayout from '../components/layout/DashboardLayout';
import { useAuth } from '../App';
import { call, API } from '../components/gm/common';
import { CryptoMarket, Practice } from '../components/crypto/Market';
import { KushKanda, KushKandaAdmin, Promote, PressRoom } from '../components/crypto/Services';
import { Leaderboard, PriceAlerts } from '../components/crypto/Extras';
import { useLocation } from 'react-router-dom';

const TABS = [['market', 'Live market'], ['practice', 'Practice trading'], ['leaderboard', 'Leaderboard'], ['alerts', 'Price alerts'], ['kushkanda', 'KushKanda'], ['promote', 'Promote'], ['press', 'Press releases'], ['briefing', 'Daily briefing']];

const Briefings = () => {
  const [d, setD] = useState(null);
  const [playing, setPlaying] = useState(null);
  const audio = useRef(null);
  useEffect(() => { call('/crypto/briefings').then(setD).catch((e) => setD({ error: e.message })); return () => audio.current?.pause(); }, []);
  const toggle = (ep) => {
    if (playing === ep.episode_id) { audio.current.pause(); setPlaying(null); return; }
    audio.current?.pause();
    audio.current = new Audio(`${API}/media/episodes/${ep.episode_id}.mp3`);
    audio.current.play().then(() => setPlaying(ep.episode_id)).catch(() => setPlaying(null));
  };
  if (!d) return null;
  if (d.error) return <p className="text-sm text-zinc-400" data-testid="crypto-briefing-locked">{d.error}</p>;
  return (
    <div className="space-y-3" data-testid="crypto-briefings">
      <p className="text-xs text-zinc-500">Alex and Sophie record Crypto on Wall Street every morning at 7:45am New York time.</p>
      {d.episodes.map((ep) => (
        <div key={ep.episode_id} className="border border-white/10 p-4 flex items-start gap-4" data-testid={`crypto-briefing-${ep.episode_id}`}>
          {ep.audio_status === 'ready' && <button type="button" onClick={() => toggle(ep)} className="w-10 h-10 rounded-full bg-white text-black flex items-center justify-center shrink-0" aria-label="Play briefing" data-testid={`crypto-briefing-play-${ep.episode_id}`}>{playing === ep.episode_id ? <Pause size={16} /> : <Play size={16} />}</button>}
          <div><p className="font-semibold">{ep.title}</p><p className="text-sm text-zinc-400">{ep.summary}</p></div>
        </div>
      ))}
      {!d.episodes.length && <p className="text-sm text-zinc-500" data-testid="crypto-briefing-empty">The first crypto briefing arrives tomorrow morning.</p>}
    </div>
  );
};

export default function Crypto() {
  const { user } = useAuth();
  const [tab, setTab] = useState(() => (new URLSearchParams(window.location.search).get('promo_session') ? 'promote' : (window.location.hash.slice(1) || 'market')));
  const [coin, setCoin] = useState(null);
  const loc = useLocation();
  useEffect(() => { const h = loc.hash.slice(1); if (h && TABS.some(([k]) => k === h)) setTab(h); }, [loc.hash]);
  return (
    <DashboardLayout>
      <div className="p-6 sm:p-10 max-w-6xl" data-testid="crypto-page">
        <p className="text-[10px] uppercase tracking-[0.4em] text-zinc-500">Crypto</p>
        <h1 className="text-4xl sm:text-5xl font-bold tracking-tight mt-3">Crypto markets, live.</h1>
        <div className="flex flex-wrap gap-2 mt-8 mb-8 border-b border-white/10 pb-4">
          {TABS.map(([k, l]) => <button key={k} type="button" onClick={() => setTab(k)} data-testid={`crypto-tab-${k}`} className={`px-4 py-2 text-[11px] uppercase tracking-[0.2em] border ${tab === k ? 'bg-white text-black border-white' : 'border-white/25 text-zinc-300 hover:text-white'}`}>{l}</button>)}
        </div>
        {tab === 'market' && <CryptoMarket onPractice={(c) => { setCoin(c); setTab('practice'); }} />}
        {tab === 'practice' && <Practice coin={coin} />}
        {tab === 'kushkanda' && <><KushKanda />{user?.is_admin && <KushKandaAdmin />}</>}
        {tab === 'leaderboard' && <Leaderboard />}
        {tab === 'alerts' && <PriceAlerts />}
        {tab === 'promote' && <Promote />}
        {tab === 'press' && <PressRoom isAdmin={!!user?.is_admin} />}
        {tab === 'briefing' && <Briefings />}
      </div>
    </DashboardLayout>
  );
}
