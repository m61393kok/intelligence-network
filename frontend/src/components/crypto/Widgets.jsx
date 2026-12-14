import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Trophy, Bitcoin } from 'lucide-react';
import { LineChart, Line, ResponsiveContainer, YAxis } from 'recharts';
import { call } from '../gm/common';
import { usd, pct } from './Market';

const left = (to) => {
  const ms = Math.max(0, new Date(to) - Date.now());
  return [Math.floor(ms / 864e5), Math.floor((ms / 36e5) % 24), Math.floor((ms / 6e4) % 60), Math.floor((ms / 1e3) % 60)];
};

export const KushKandaCountdown = () => {
  const [d, setD] = useState(null);
  const [, tick] = useState(0);
  useEffect(() => { call('/crypto/kushkanda').then(setD).catch(() => {}); const t = setInterval(() => tick((x) => x + 1), 1000); return () => clearInterval(t); }, []);
  if (!d) return null;
  const live = d.status === 'launched';
  const parts = d.launch_at && !live ? left(d.launch_at) : null;
  return (
    <section className="py-16 px-6 lg:px-12 bg-black border-y border-white/10" data-testid="kushkanda-countdown">
      <div className="max-w-6xl mx-auto flex flex-wrap items-center gap-10 justify-between">
        <div>
          <p className="text-[10px] uppercase tracking-[0.5em] text-zinc-500">{live ? 'Now live' : 'Coming soon'}</p>
          <h2 className="text-4xl sm:text-5xl font-bold mt-3">KushKanda</h2>
          <p className="text-zinc-400 mt-3 font-mono text-sm" data-testid="kushkanda-countdown-waitlist">{d.waitlist.toLocaleString('en-US')} on the waitlist</p>
        </div>
        {parts && (
          <div className="flex gap-4 font-mono" data-testid="kushkanda-countdown-timer">
            {['Days', 'Hours', 'Min', 'Sec'].map((l, i) => (
              <div key={l} className="border border-white/20 w-20 h-24 flex flex-col items-center justify-center">
                <span className="text-3xl text-white">{String(parts[i]).padStart(2, '0')}</span><span className="text-[10px] uppercase tracking-[0.2em] text-zinc-500">{l}</span>
              </div>
            ))}
          </div>
        )}
        {!parts && !live && <p className="text-zinc-400 text-sm">Launch date to be announced</p>}
        <Link to="/crypto#kushkanda" className="bg-white text-black px-8 h-12 inline-flex items-center text-[11px] uppercase tracking-[0.3em] font-semibold hover:bg-zinc-200" data-testid="kushkanda-countdown-cta">
          {live ? 'Buy KushKanda' : d.joined ? "You're on the list" : 'Join the waitlist'}
        </Link>
      </div>
    </section>
  );
};

export const CoinStrip = () => {
  const [d, setD] = useState(null);
  const [badges, setBadges] = useState([]);
  useEffect(() => {
    call('/crypto/watchlist').then(setD).catch(() => setD({ coins: [] }));
    call('/crypto/badges/me').then((b) => setBadges(b.badges)).catch(() => {});
  }, []);
  if (!d) return null;
  return (
    <section className="border border-white/10 p-5" data-testid="coin-strip">
      <div className="flex flex-wrap items-center gap-3 mb-4">
        <h2 className="flex items-center gap-2 text-[11px] uppercase tracking-[0.3em] text-zinc-400"><Bitcoin size={12} />Watched coins</h2>
        {badges.slice(0, 3).map((b) => (
          <span key={b.week} className="flex items-center gap-1 border border-white px-2 py-0.5 text-[10px] uppercase tracking-[0.2em]" data-testid={`champion-badge-${b.week}`}>
            <Trophy size={10} />Practice Champion {b.week} · +{b.return_pct}%
          </span>
        ))}
      </div>
      {d.coins.length === 0 ? (
        <p className="text-sm text-zinc-500" data-testid="coin-strip-empty">Pick coins in <Link to="/crypto#alerts" className="underline text-white">Crypto price alerts</Link> to watch them here.</p>
      ) : (
        <div className="flex gap-3 overflow-x-auto pb-1">
          {d.coins.map((c) => (
            <Link key={c.id} to={`/crypto/coin/${c.id}`} className="min-w-[170px] border border-white/10 px-4 py-3 hover:border-white/40" data-testid={`coin-strip-${c.id}`}>
              <p className="text-sm text-white">{c.name} <span className="font-mono text-xs text-zinc-500">{c.symbol}</span></p>
              <p className="font-mono text-sm mt-1">{usd(c.price)} <span className="text-xs text-zinc-400">{pct(c.change_24h)}</span></p>
              {c.spark?.length > 1 && <div className="h-8 mt-1"><ResponsiveContainer><LineChart data={c.spark.map((p, i) => ({ i, p }))}><YAxis hide domain={['dataMin', 'dataMax']} /><Line dataKey="p" stroke="#fff" strokeWidth={1} dot={false} isAnimationActive={false} /></LineChart></ResponsiveContainer></div>}
            </Link>
          ))}
        </div>
      )}
    </section>
  );
};
