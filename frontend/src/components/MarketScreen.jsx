import React, { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import { fmtPct, fmtPrice } from './MarketTicker';

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

const IndexTile = ({ q, i }) => (
  <motion.div initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.5 + i * 0.08 }}
    className="p-4 sm:p-5 border-r border-b border-white/10 last:border-r-0" data-testid={`screen-index-${q.symbol}`}>
    <p className="text-[10px] uppercase tracking-[0.3em] text-zinc-300 truncate">{q.name}</p>
    <p className="font-mono text-2xl sm:text-3xl text-white mt-2 tabular-nums">{fmtPrice(q.price)}</p>
    <p className={`font-mono text-sm tabular-nums ${q.pct >= 0 ? 'text-white' : 'text-zinc-500'}`}>
      {q.pct == null ? '' : q.pct >= 0 ? '▲ ' : '▼ '}{fmtPct(q.pct)}
    </p>
  </motion.div>
);

const SectorTile = ({ s }) => {
  const pct = s.pct ?? 0;
  const strength = Math.min(Math.abs(pct) / 2, 1);
  const up = pct >= 0;
  const style = up ? { backgroundColor: `rgba(255,255,255,${0.08 + strength * 0.82})` } : { backgroundColor: `rgba(255,255,255,${0.03})`, opacity: 1 - strength * 0.35 };
  const dark = up && strength > 0.45;
  return (
    <div style={style} className={`p-3 min-h-[74px] flex flex-col justify-between border border-black/40 ${up ? '' : 'bg-[repeating-linear-gradient(135deg,transparent_0px,transparent_6px,rgba(255,255,255,0.05)_6px,rgba(255,255,255,0.05)_7px)]'}`}
      data-testid={`sector-${s.symbol}`} title={`${s.name} (${s.symbol})`}>
      <span className={`text-[10px] uppercase tracking-[0.15em] truncate ${dark ? 'text-black/70' : 'text-zinc-300'}`}>{s.name}</span>
      <span className={`font-mono text-base tabular-nums ${dark ? 'text-black font-semibold' : up ? 'text-white' : 'text-zinc-400'}`}>{fmtPct(s.pct)}</span>
    </div>
  );
};

export const SectorHeatmap = ({ sectors }) => {
  const list = (sectors || []).filter((s) => s.pct != null).sort((a, b) => b.pct - a.pct);
  if (!list.length) return null;
  return (
    <div className="border-t border-white/15" data-testid="sector-heatmap">
      <p className="px-4 sm:px-5 pt-3 text-[10px] uppercase tracking-[0.3em] text-zinc-400">Where money moved · S&P sectors</p>
      <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-6 xl:grid-cols-11 gap-px p-px mt-2">{list.map((s) => <SectorTile key={s.symbol} s={s} />)}</div>
    </div>
  );
};

const StockCell = ({ q }) => {
  const up = (q.pct ?? 0) >= 0;
  return (
    <div className={`px-3 py-2 border border-white/5 transition-colors ${up ? 'bg-white/[0.06]' : 'bg-black/60'}`} data-testid={`screen-stock-${q.symbol}`}>
      <div className="flex items-baseline justify-between gap-2">
        <span className="font-mono text-xs font-semibold text-white">{q.symbol}</span>
        <span className="text-[8px] uppercase text-zinc-600">{q.exchange}</span>
      </div>
      <div className="flex items-baseline justify-between gap-2 font-mono tabular-nums">
        <span className="text-[13px] text-zinc-200">{fmtPrice(q.price)}</span>
        <span className={`text-[11px] ${up ? 'text-white' : 'text-zinc-500'}`}>{fmtPct(q.pct)}</span>
      </div>
    </div>
  );
};

export const MarketScreen = () => {
  const [data, setData] = useState(null);
  const [now, setNow] = useState(new Date());
  useEffect(() => {
    const load = () => fetch(`${API}/markets/ticker`).then((r) => r.json()).then(setData).catch(() => {});
    load();
    const poll = setInterval(load, 60000);
    const clock = setInterval(() => setNow(new Date()), 1000);
    return () => { clearInterval(poll); clearInterval(clock); };
  }, []);
  if (!data?.configured) return null;
  const quotes = data.quotes.filter((q) => q.price != null);
  if (!quotes.length) return null;
  const indexSymbols = ['SPY', 'QQQ', 'DIA', 'IWM'];
  const indexes = quotes.filter((q) => indexSymbols.includes(q.symbol));
  const stocks = quotes.filter((q) => !indexSymbols.includes(q.symbol));
  const status = data.status || {};
  return (
    <motion.div initial={{ opacity: 0, y: 30 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.8, delay: 0.4 }}
      className="relative mt-16 border border-white/20 bg-black/70 backdrop-blur-md shadow-[0_0_80px_rgba(255,255,255,0.06)]" data-testid="market-screen">
      <div className="flex flex-wrap items-center justify-between gap-3 px-4 sm:px-5 py-3 border-b border-white/15">
        <div className="flex items-center gap-3">
          <span className={`w-2 h-2 rounded-full ${status.is_open ? 'bg-white animate-pulse' : 'bg-zinc-600'}`} />
          <span className="font-mono text-[11px] uppercase tracking-[0.3em] text-white" data-testid="market-screen-status">
            NYSE · Nasdaq · {status.is_open ? 'Market open' : 'Market closed'}
          </span>
        </div>
        <span className="font-mono text-[11px] text-zinc-400 tabular-nums" data-testid="market-screen-clock">
          {now.toLocaleTimeString('en-US', { timeZone: 'America/New_York', hour12: false })} NEW YORK
        </span>
      </div>
      <div className="grid grid-cols-2 lg:grid-cols-4">{indexes.map((q, i) => <IndexTile key={q.symbol} q={q} i={i} />)}</div>
      <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-8 gap-px p-px">{stocks.map((q) => <StockCell key={q.symbol} q={q} />)}</div>
      <SectorHeatmap sectors={data.sectors} />
      <div className="absolute inset-0 pointer-events-none opacity-[0.06] bg-[repeating-linear-gradient(0deg,#fff_0px,#fff_1px,transparent_1px,transparent_3px)]" />
    </motion.div>
  );
};
