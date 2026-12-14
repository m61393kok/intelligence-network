import React, { useEffect, useState } from 'react';
import { toast } from 'sonner';
import { Loader2, Trophy, Bell } from 'lucide-react';
import { call } from '../gm/common';
import { usd } from './Market';

export const Leaderboard = () => {
  const [d, setD] = useState(null);
  const [champs, setChamps] = useState([]);
  useEffect(() => { call('/crypto/leaderboard').then(setD).catch((e) => toast.error(e.message)); call('/crypto/champions').then((c) => setChamps(c.champions)).catch(() => {}); }, []);
  if (!d) return <Loader2 className="w-5 h-5 animate-spin" />;
  return (
    <div className="max-w-3xl" data-testid="crypto-leaderboard">
      <p className="flex items-center gap-2 text-[10px] uppercase tracking-[0.3em] text-zinc-500"><Trophy size={12} />Practice leaderboard · {d.week}</p>
      <p className="text-xs text-zinc-500 mt-1">{d.note}</p>
      {champs.length > 0 && <p className="mt-3 text-xs flex flex-wrap gap-3" data-testid="crypto-champions">{champs.slice(0, 5).map((c) => <span key={c.week} className="flex items-center gap-1 border border-white/30 px-2 py-0.5"><Trophy size={10} />{c.week}: {c.name} +{c.return_pct}%</span>)}</p>}
      {d.me && <p className="mt-3 font-mono text-sm" data-testid="crypto-leaderboard-me">You: #{d.me.rank} · {d.me.return_pct > 0 ? '+' : ''}{d.me.return_pct}%</p>}
      <div className="mt-4 border border-white/10 divide-y divide-white/10">
        {d.leaders.map((r) => (
          <div key={r.rank} className={`flex items-center gap-4 px-4 py-2 text-sm ${r.me ? 'bg-white/10' : ''}`} data-testid={`crypto-leader-${r.rank}`}>
            <span className="font-mono w-8 text-zinc-500">#{r.rank}</span><span className="flex-1">{r.name}{r.me ? ' (you)' : ''}</span>
            <span className="font-mono">{r.return_pct > 0 ? '+' : ''}{r.return_pct}%</span><span className="font-mono text-zinc-500 w-32 text-right">{usd(r.value)}</span>
          </div>
        ))}
        {!d.leaders.length && <p className="p-4 text-sm text-zinc-500">No practice traders yet this week.</p>}
      </div>
    </div>
  );
};

export const PriceAlerts = () => {
  const [s, setS] = useState(null);
  const [coins, setCoins] = useState([]);
  useEffect(() => { call('/crypto/alerts').then(setS); call('/crypto/markets').then((d) => setCoins(d.coins)); }, []);
  const save = (next) => call('/crypto/alerts', 'PUT', next).then((d) => { setS(d); toast.success(d.enabled ? 'Alerts saved' : 'Alerts off'); }).catch((e) => toast.error(e.message));
  if (!s) return <Loader2 className="w-5 h-5 animate-spin" />;
  const toggleCoin = (id) => setS({ ...s, coin_ids: s.coin_ids.includes(id) ? s.coin_ids.filter((x) => x !== id) : [...s.coin_ids, id] });
  return (
    <div className="space-y-4 max-w-4xl" data-testid="crypto-alerts">
      <p className="flex items-center gap-2 text-[10px] uppercase tracking-[0.3em] text-zinc-500"><Bell size={12} />Email me when a coin I watch moves sharply in 24 hours (checked hourly, once per coin per day)</p>
      <div className="flex flex-wrap gap-1.5">
        {coins.map((c) => (
          <button key={c.id} type="button" onClick={() => toggleCoin(c.id)} data-testid={`crypto-alert-coin-${c.id}`}
            className={`px-2 py-1 text-[11px] border ${s.coin_ids.includes(c.id) ? 'bg-white text-black border-white' : 'border-white/20 text-zinc-400'}`}>{c.symbol}</button>
        ))}
      </div>
      <div className="flex items-center gap-3 text-xs">
        <select value={s.threshold_pct} onChange={(e) => setS({ ...s, threshold_pct: Number(e.target.value) })} className="bg-black border border-white/20 h-10 px-2" data-testid="crypto-alert-threshold">
          {[2, 3, 5, 10, 15, 20].map((v) => <option key={v} value={v}>Move ≥ {v}%</option>)}
        </select>
        <button type="button" onClick={() => save({ ...s, enabled: true })} disabled={!s.coin_ids.length} className="bg-white text-black px-5 h-10 uppercase tracking-[0.2em] font-semibold disabled:opacity-30" data-testid="crypto-alert-save">Save & turn on</button>
        {s.enabled && <button type="button" onClick={() => save({ ...s, enabled: false })} className="underline text-zinc-400" data-testid="crypto-alert-off">Turn off</button>}
        <span className="text-zinc-500" data-testid="crypto-alert-status">{s.enabled ? `On · ${s.coin_ids.length} coins` : 'Off'}</span>
      </div>
    </div>
  );
};
