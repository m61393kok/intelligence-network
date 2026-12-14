import React, { useEffect, useState } from 'react';
import { toast } from 'sonner';
import { LineChart, Line, ResponsiveContainer, YAxis } from 'recharts';
import { ExternalLink, Loader2 } from 'lucide-react';
import { call } from '../gm/common';

export const usd = (v, d = 2) => (v == null ? '—' : `$${Number(v).toLocaleString('en-US', { maximumFractionDigits: v < 1 ? 6 : d })}`);
export const pct = (v) => (v == null ? '—' : `${v > 0 ? '+' : ''}${v.toFixed(2)}%`);

const Spark = ({ data }) => (
  <div className="h-8 w-28"><ResponsiveContainer><LineChart data={data.map((p, i) => ({ i, p }))}><YAxis hide domain={['dataMin', 'dataMax']} />
    <Line dataKey="p" stroke="#fff" strokeWidth={1} dot={false} isAnimationActive={false} /></LineChart></ResponsiveContainer></div>
);

export const CryptoMarket = ({ onPractice }) => {
  const [d, setD] = useState(null);
  const [news, setNews] = useState([]);
  useEffect(() => {
    const load = () => call('/crypto/markets').then(setD).catch((e) => toast.error(e.message));
    load();
    call('/crypto/news').then((n) => setNews(n.items || [])).catch(() => {});
    const t = setInterval(() => { if (!document.hidden) load(); }, 60000);
    return () => clearInterval(t);
  }, []);
  if (!d) return <Loader2 className="w-5 h-5 animate-spin" />;
  return (
    <div className="space-y-8">
      <div className="border border-white/10 overflow-x-auto" data-testid="crypto-market-table">
        <p className="px-4 py-2 text-[10px] font-mono text-zinc-500 border-b border-white/10">{d.status.toUpperCase()} · {d.source}</p>
        <table className="w-full text-sm">
          <thead className="text-[10px] uppercase tracking-[0.2em] text-zinc-500"><tr><th className="text-left p-3">Coin</th><th className="text-right p-3">Price</th><th className="text-right p-3">24h</th><th className="text-right p-3">7d</th><th className="text-right p-3 hidden md:table-cell">Market cap</th><th className="p-3 hidden md:table-cell">7 days</th><th className="p-3" /></tr></thead>
          <tbody>
            {d.coins.map((c) => (
              <tr key={c.id} className="border-t border-white/5" data-testid={`crypto-row-${c.id}`}>
                <td className="p-3"><span className="flex items-center gap-2">{c.image && <img src={c.image} alt="" className="w-5 h-5 grayscale" />}<a href={`/crypto/coin/${c.id}`} className="text-white hover:underline" data-testid={`crypto-coin-link-${c.id}`}>{c.name}</a><span className="text-zinc-500 font-mono text-xs">{c.symbol}</span></span></td>
                <td className="p-3 text-right font-mono" data-testid={`crypto-price-${c.id}`}>{usd(c.price)}</td>
                <td className="p-3 text-right font-mono">{pct(c.change_24h)}</td>
                <td className="p-3 text-right font-mono text-zinc-400">{pct(c.change_7d)}</td>
                <td className="p-3 text-right font-mono text-zinc-400 hidden md:table-cell">{usd(c.market_cap, 0)}</td>
                <td className="p-3 hidden md:table-cell">{c.spark.length > 1 && <Spark data={c.spark} />}</td>
                <td className="p-3 whitespace-nowrap text-xs">
                  <button type="button" onClick={() => onPractice(c)} className="underline mr-3" data-testid={`crypto-practice-${c.id}`}>Practice trade</button>
                  <a href={d.exchange_link.replace('{id}', c.id)} target="_blank" rel="noopener noreferrer" className="underline inline-flex items-center gap-1" data-testid={`crypto-exchange-${c.id}`}>Buy / Sell on Coinbase<ExternalLink size={10} /></a>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {!d.coins.length && <p className="p-6 text-sm text-zinc-500">Prices are unavailable right now — try again in a minute.</p>}
      </div>
      <div data-testid="crypto-news">
        <p className="text-[10px] uppercase tracking-[0.3em] text-zinc-500 mb-2">Crypto headlines · Google News (links to original publishers)</p>
        {news.slice(0, 10).map((n, i) => <a key={i} href={n.url} target="_blank" rel="noopener noreferrer" className="block py-2 border-b border-white/5 text-sm hover:text-white" data-testid={`crypto-news-${i}`}>{n.headline} <span className="text-xs text-zinc-500">· {n.outlet}</span></a>)}
      </div>
    </div>
  );
};

export const Practice = ({ coin }) => {
  const [w, setW] = useState(null);
  const [coins, setCoins] = useState([]);
  const qs = new URLSearchParams(window.location.search);
  const [f, setF] = useState({ coin_id: coin?.id || qs.get('coin') || 'bitcoin', side: qs.get('side') === 'sell' ? 'sell' : 'buy', usd: 1000 });
  const load = () => call('/crypto/practice').then(setW).catch((e) => toast.error(e.message));
  useEffect(() => { load(); call('/crypto/markets').then((d) => setCoins(d.coins)); }, []);
  useEffect(() => { if (coin) setF((x) => ({ ...x, coin_id: coin.id })); }, [coin]);
  const order = async () => {
    try { const r = await call('/crypto/practice/order', 'POST', { ...f, usd: Number(f.usd) }); toast.success(`Practice ${f.side}: ${r.qty.toFixed(6)} at ${usd(r.price)}`); load(); } catch (e) { toast.error(e.message); }
  };
  if (!w) return <Loader2 className="w-5 h-5 animate-spin" />;
  return (
    <div className="space-y-6" data-testid="crypto-practice">
      <p className="border border-white/30 px-4 py-2 text-xs font-mono" data-testid="crypto-practice-banner">{w.note}</p>
      <div className="flex flex-wrap gap-8 font-mono">
        <div><p className="text-[10px] text-zinc-500 uppercase">Practice cash</p><p className="text-xl" data-testid="crypto-practice-cash">{usd(w.cash)}</p></div>
        <div><p className="text-[10px] text-zinc-500 uppercase">Total value</p><p className="text-xl">{usd(w.total_value)}</p></div>
        <div><p className="text-[10px] text-zinc-500 uppercase">P&L</p><p className="text-xl" data-testid="crypto-practice-pnl">{usd(w.pnl)}</p></div>
      </div>
      <div className="flex flex-wrap gap-2 items-center text-xs">
        <select value={f.coin_id} onChange={(e) => setF({ ...f, coin_id: e.target.value })} className="bg-black border border-white/20 h-10 px-2" data-testid="crypto-order-coin">
          {coins.map((c) => <option key={c.id} value={c.id}>{c.name} · {usd(c.price)}</option>)}
        </select>
        {['buy', 'sell'].map((s) => <button key={s} type="button" onClick={() => setF({ ...f, side: s })} data-testid={`crypto-order-${s}`} className={`h-10 px-4 border uppercase tracking-[0.2em] ${f.side === s ? 'bg-white text-black' : 'border-white/30'}`}>{s}</button>)}
        <input type="number" min="1" value={f.usd} onChange={(e) => setF({ ...f, usd: e.target.value })} className="bg-black border border-white/20 h-10 px-2 w-32 font-mono" data-testid="crypto-order-usd" />
        <button type="button" onClick={order} className="bg-white text-black h-10 px-5 uppercase tracking-[0.2em] font-semibold" data-testid="crypto-order-submit">Place practice order</button>
        <button type="button" onClick={() => window.confirm('Reset to $100,000 practice cash?') && call('/crypto/practice/reset', 'POST').then(load)} className="underline text-zinc-400 ml-auto" data-testid="crypto-practice-reset">Reset</button>
      </div>
      {w.holdings.length > 0 && <div className="text-sm space-y-1" data-testid="crypto-holdings">{w.holdings.map((h) => <p key={h.coin_id} className="font-mono">{h.name}: {h.qty.toFixed(6)} · {usd(h.value)}</p>)}</div>}
      {w.orders.length > 0 && <div className="text-xs text-zinc-500 space-y-1">{w.orders.map((o) => <p key={o.order_id}>{new Date(o.at).toLocaleString()} · {o.side} {o.qty.toFixed(6)} {o.coin_id} at {usd(o.price)} ({usd(o.usd)})</p>)}</div>}
    </div>
  );
};
