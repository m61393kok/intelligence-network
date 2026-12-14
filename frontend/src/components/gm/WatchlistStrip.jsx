import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Star, Bell, Loader2 } from 'lucide-react';
import { toast } from 'sonner';
import { LineChart, Line, ResponsiveContainer, YAxis, Tooltip } from 'recharts';

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;
const req = (path, opts = {}) => fetch(`${API}${path}`, { credentials: 'include', headers: { 'Content-Type': 'application/json' }, ...opts })
  .then(async (r) => { const d = await r.json().catch(() => ({})); if (!r.ok) throw new Error(d.detail || 'Request failed'); return d; });
const pct = (v) => (v == null ? '—' : `${v > 0 ? '+' : ''}${v.toFixed(2)}%`);

const Spark = ({ points, slug }) => {
  if (!points?.length) return <div className="h-10 mt-2 flex items-center text-[10px] text-zinc-600" data-testid={`watch-spark-empty-${slug}`}>No 30-day history</div>;
  return (
    <div className="h-10 mt-2" data-testid={`watch-spark-${slug}`} title="USD cross, last 30 days (ECB reference)">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={points}>
          <YAxis hide domain={['dataMin', 'dataMax']} reversed />
          <Tooltip contentStyle={{ background: '#000', border: '1px solid #333', fontSize: 11 }} labelFormatter={(_, p) => p?.[0]?.payload?.date}
            formatter={(v) => [Number(v).toFixed(4), 'per USD']} />
          <Line type="monotone" dataKey="rate" stroke="#fff" strokeWidth={1.25} dot={false} isAnimationActive={false} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
};

const Tile = ({ it }) => (
  <Link to={`/global-markets/${it.slug}`} className="min-w-[200px] border border-white/10 px-4 py-3 hover:border-white/40 transition-colors" data-testid={`watch-strip-${it.slug}`}>
    <p className="text-sm text-white truncate">{it.name}</p>
    <div className="mt-2 flex items-baseline justify-between gap-3 font-mono text-xs">
      <span className="text-zinc-400">{it.fx.currency || '—'}</span>
      <span className={it.fx.change_pct == null ? 'text-zinc-600' : 'text-white'} data-testid={`watch-strip-fx-${it.slug}`}>
        {it.fx.change_pct == null ? 'Unavailable' : `${pct(it.fx.change_pct)} vs USD`}
      </span>
    </div>
    <div className="mt-1 flex items-baseline justify-between gap-3 font-mono text-[11px] text-zinc-500">
      <span>{it.market ? `${it.market.ticker} proxy` : 'Market'}</span>
      <span data-testid={`watch-strip-mkt-${it.slug}`}>{it.market ? `${pct(it.market.change_pct)} · ${it.market.status}` : 'Unavailable'}</span>
    </div>
    <Spark points={it.spark} slug={it.slug} />
    <p className="mt-1 text-[10px] text-zinc-600">{it.fx.as_of ? `ECB ref ${it.fx.as_of} · ${it.fx.status}` : it.fx.note}</p>
  </Link>
);

const AlertToggle = () => {
  const [s, setS] = useState(null);
  useEffect(() => { req('/gm/alerts/settings').then(setS).catch(() => {}); }, []);
  const save = async (next) => {
    try { setS(await req('/gm/alerts/settings', { method: 'PUT', body: JSON.stringify(next) })); toast.success(next.enabled ? 'Country alerts on' : 'Country alerts off'); }
    catch (e) { toast.error(e.message); }
  };
  if (!s) return null;
  return (
    <div className="flex flex-wrap items-center gap-3 text-xs text-zinc-400" data-testid="country-alerts-controls">
      <button type="button" onClick={() => save({ ...s, enabled: !s.enabled })} data-testid="country-alerts-toggle"
        className={`flex items-center gap-2 px-3 py-1.5 border transition-colors ${s.enabled ? 'border-white text-white' : 'border-white/20 hover:text-white'}`}>
        <Bell size={12} />{s.enabled ? 'Email alerts on' : 'Email me sharp moves'}
      </button>
      <select value={s.threshold_pct} onChange={(e) => save({ ...s, threshold_pct: Number(e.target.value) })} className="bg-black border border-white/20 h-8 px-2"
        data-testid="country-alerts-threshold">
        {[0.5, 1, 2, 3, 5].map((v) => <option key={v} value={v}>Move ≥ {v}%</option>)}
      </select>
      <button type="button" onClick={() => req('/gm/alerts/preview', { method: 'POST' }).then((d) => toast.success(`Preview sent to ${d.to}`)).catch((e) => toast.error(e.message))}
        className="underline hover:text-white" data-testid="country-alerts-preview">Send preview</button>
    </div>
  );
};

export const WatchlistStrip = () => {
  const [items, setItems] = useState(null);
  useEffect(() => { req('/gm/favorites/strip').then((d) => setItems(d.items)).catch(() => setItems([])); }, []);
  return (
    <section className="border border-white/10 p-5" data-testid="watchlist-strip">
      <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
        <h2 className="flex items-center gap-2 text-[11px] uppercase tracking-[0.3em] text-zinc-400"><Star size={12} />Starred countries</h2>
        <AlertToggle />
      </div>
      {items === null && <Loader2 className="w-4 h-4 animate-spin text-zinc-500" />}
      {items?.length === 0 && (
        <p className="text-sm text-zinc-500" data-testid="watchlist-strip-empty">Star countries on <Link to="/global-markets" className="underline text-white">Global Markets</Link> or press / to search — they’ll show here with their currency and market move.</p>
      )}
      {items?.length > 0 && <div className="flex gap-3 overflow-x-auto pb-1">{items.map((it) => <Tile key={it.slug} it={it} />)}</div>}
      <p className="mt-3 text-[10px] text-zinc-600">Currency: USD cross derived from ECB reference rates, day-over-day (indicative); chart = last 30 days, rising line = local currency stronger. Market: US-listed single-country ETF via Finnhub.</p>
    </section>
  );
};
