import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { Loader2, ExternalLink } from 'lucide-react';
import { AreaChart, Area, ResponsiveContainer, XAxis, YAxis, Tooltip } from 'recharts';
import DashboardLayout from '../components/layout/DashboardLayout';
import { call } from '../components/gm/common';
import { usd, pct } from '../components/crypto/Market';

export default function CoinDetail() {
  const { id } = useParams();
  const nav = useNavigate();
  const [d, setD] = useState(null);
  const [err, setErr] = useState('');
  useEffect(() => { setD(null); call(`/crypto/coins/${id}`).then(setD).catch((e) => setErr(e.message)); }, [id]);
  return (
    <DashboardLayout>
      <div className="p-6 sm:p-10 max-w-6xl" data-testid="coin-detail">
        <Link to="/crypto" className="text-xs underline text-zinc-400">← Crypto market</Link>
        {err && <p className="mt-6 text-zinc-400" data-testid="coin-detail-error">{err}</p>}
        {!d && !err && <Loader2 className="w-6 h-6 animate-spin mt-8" />}
        {d && (
          <>
            <div className="flex flex-wrap items-end gap-6 mt-4">
              <h1 className="text-4xl sm:text-5xl font-bold flex items-center gap-3" data-testid="coin-detail-name">{d.coin.image && <img src={d.coin.image} alt="" className="w-10 h-10 grayscale" />}{d.coin.name}<span className="font-mono text-lg text-zinc-500">{d.coin.symbol}</span></h1>
              <p className="font-mono text-3xl" data-testid="coin-detail-price">{usd(d.coin.price)}</p>
              <p className="font-mono text-sm text-zinc-400">24h {pct(d.coin.change_24h)} · 7d {pct(d.coin.change_7d)} · cap {usd(d.coin.market_cap, 0)}</p>
            </div>
            <div className="flex flex-wrap gap-3 mt-6">
              {['buy', 'sell'].map((s) => <button key={s} type="button" onClick={() => nav(`/crypto?coin=${id}&side=${s}#practice`)} className="border border-white px-5 h-10 text-[11px] uppercase tracking-[0.2em] hover:bg-white hover:text-black" data-testid={`coin-practice-${s}`}>Practice {s}</button>)}
              <a href={`https://www.coinbase.com/price/${id}`} target="_blank" rel="noopener noreferrer" className="bg-white text-black px-5 h-10 text-[11px] uppercase tracking-[0.2em] font-semibold inline-flex items-center gap-2" data-testid="coin-exchange">Buy / Sell on Coinbase<ExternalLink size={12} /></a>
            </div>
            <section className="border border-white/10 p-5 mt-8" data-testid="coin-chart">
              <p className="text-[10px] font-mono text-zinc-500 mb-3">{d.chart_status.toUpperCase()} · {d.source}</p>
              {d.chart.length ? (
                <div className="h-72"><ResponsiveContainer><AreaChart data={d.chart}><XAxis dataKey="date" tick={{ fill: '#666', fontSize: 10 }} minTickGap={40} /><YAxis domain={['auto', 'auto']} tick={{ fill: '#666', fontSize: 10 }} width={70} tickFormatter={(v) => usd(v, 0)} />
                  <Tooltip contentStyle={{ background: '#000', border: '1px solid #333' }} formatter={(v) => [usd(v), 'Close']} /><Area dataKey="price" stroke="#fff" fill="#ffffff22" strokeWidth={1.5} isAnimationActive={false} /></AreaChart></ResponsiveContainer></div>
              ) : <p className="text-sm text-zinc-500">90-day history is unavailable right now.</p>}
            </section>
            <section className="mt-8" data-testid="coin-news">
              <p className="text-[10px] uppercase tracking-[0.3em] text-zinc-500 mb-2">{d.coin.name} news · {d.news.aggregator}</p>
              {d.news.items.slice(0, 10).map((n, i) => <a key={i} href={n.url} target="_blank" rel="noopener noreferrer" className="block py-2 border-b border-white/5 text-sm hover:text-white" data-testid={`coin-news-${i}`}>{n.headline} <span className="text-xs text-zinc-500">· {n.outlet}</span></a>)}
              {!d.news.items.length && <p className="text-sm text-zinc-500">No headlines right now.</p>}
            </section>
          </>
        )}
      </div>
    </DashboardLayout>
  );
}
