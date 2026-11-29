import React, { useEffect, useState } from 'react';

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

export const fmtPct = (v) => (v == null ? '—' : `${v >= 0 ? '+' : ''}${v.toFixed(2)}%`);
export const fmtPrice = (v) => (v == null ? '—' : v.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 }));

const TickerItem = ({ q }) => (
  <span className="inline-flex items-center gap-2 px-5 font-mono text-[11px] whitespace-nowrap" data-testid={`ticker-${q.symbol}`}>
    <span className="text-white font-semibold">{q.symbol}</span>
    {q.exchange && <span className="text-zinc-600 text-[9px] uppercase">{q.exchange}</span>}
    <span className="text-zinc-300">{fmtPrice(q.price)}</span>
    <span className={q.pct == null ? 'text-zinc-600' : q.pct >= 0 ? 'text-white' : 'text-zinc-500'}>
      {q.pct == null ? '' : q.pct >= 0 ? '▲' : '▼'} {fmtPct(q.pct)}
    </span>
  </span>
);

export const MarketTicker = () => {
  const [quotes, setQuotes] = useState([]);
  useEffect(() => {
    const load = () => fetch(`${API}/markets/ticker`).then((r) => r.json()).then((d) => d.configured && setQuotes(d.quotes.filter((q) => q.price != null))).catch(() => {});
    load();
    const t = setInterval(load, 60000);
    return () => clearInterval(t);
  }, []);
  if (!quotes.length) return null;
  return (
    <div className="overflow-hidden border-t border-white/10 py-1.5 group" data-testid="market-ticker">
      <div className="flex w-max animate-[ticker_60s_linear_infinite] group-hover:[animation-play-state:paused]">
        {[...quotes, ...quotes].map((q, i) => <TickerItem key={`${q.symbol}-${i}`} q={q} />)}
      </div>
    </div>
  );
};
