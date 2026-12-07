import React, { useEffect, useState } from 'react';
import { Loader2 } from 'lucide-react';
import { call } from './api';

const usd = (n) => `$${Number(n).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const date = (iso) => (iso ? new Date(iso).toLocaleDateString('en-US', { month: 'short', day: 'numeric' }) : '—');

const Stat = ({ label, value, testid }) => (
  <div className="border border-white/15 p-5">
    <p className="text-[10px] uppercase tracking-[0.3em] text-zinc-500">{label}</p>
    <p className="font-mono text-2xl sm:text-3xl font-bold mt-2" data-testid={testid}>{value}</p>
  </div>
);

export const SpotlightRevenue = () => {
  const [d, setD] = useState(null);
  useEffect(() => { call('/spotlight/admin/summary').then(setD).catch(() => setD(false)); }, []);
  if (d === null) return <Loader2 className="w-5 h-5 animate-spin mb-8" />;
  if (!d) return null;
  return (
    <section className="mb-12" data-testid="spotlight-revenue">
      <p className="text-[10px] uppercase tracking-[0.4em] text-zinc-500 mb-4">Spotlight revenue</p>
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <Stat label="Total sales" value={usd(d.total_revenue)} testid="spotlight-total" />
        <Stat label="Last 30 days" value={usd(d.last_30_days)} testid="spotlight-30d" />
        <Stat label="Spotlights sold" value={d.sales} testid="spotlight-count" />
        <Stat label="7-day / 30-day" value={`${d.by_plan.week} / ${d.by_plan.month}`} testid="spotlight-by-plan" />
      </div>
      <div className="grid lg:grid-cols-2 gap-6 mt-6">
        <div>
          <p className="text-xs uppercase tracking-[0.2em] text-zinc-400 mb-3">Pinned right now ({d.pinned.length})</p>
          {!d.pinned.length && <p className="text-sm text-zinc-500" data-testid="spotlight-pinned-empty">No companies pinned.</p>}
          {d.pinned.map((p) => (
            <div key={p.profile_id} className="flex justify-between border-b border-white/10 py-2 text-sm" data-testid={`spotlight-pinned-${p.profile_id}`}>
              <span>{p.name}</span><span className="font-mono text-zinc-400">until {date(p.spotlight_until)}</span>
            </div>
          ))}
        </div>
        <div>
          <p className="text-xs uppercase tracking-[0.2em] text-zinc-400 mb-3">Recent sales</p>
          {!d.recent.length && <p className="text-sm text-zinc-500" data-testid="spotlight-recent-empty">No sales yet.</p>}
          {d.recent.map((r, i) => (
            <div key={i} className="flex justify-between gap-3 border-b border-white/10 py-2 text-sm" data-testid={`spotlight-sale-${i}`}>
              <span className="min-w-0 break-words">{r.company} <span className="text-zinc-500">· {r.plan}</span></span>
              <span className="font-mono text-zinc-300 shrink-0">{usd(r.amount)} · {date(r.paid_at)}</span>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
};
