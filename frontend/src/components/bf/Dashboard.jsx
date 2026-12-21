import React from 'react';

const usd = (n) => `$${Number(n || 0).toLocaleString()}`;

const Bars = ({ title, rows, testid, money }) => {
  const max = Math.max(1, ...rows.map((r) => r.count));
  return (
    <div className="border border-white/10 p-4" data-testid={testid}>
      <p className="text-[10px] uppercase tracking-[0.3em] text-zinc-500 mb-3">{title}</p>
      {!rows.length && <p className="text-xs text-zinc-600">No leads yet</p>}
      {rows.map((r) => (
        <div key={r.key} className="mb-2">
          <div className="flex justify-between text-xs"><span className="text-zinc-300 truncate">{r.key}</span><span className="font-mono text-zinc-400">{r.count}{money ? ` · ${usd(r.value)}` : ''}</span></div>
          <div className="h-1.5 bg-white/10 mt-1"><div className="h-full bg-white transition-[width] duration-500" style={{ width: `${(r.count / max) * 100}%` }} /></div>
        </div>
      ))}
    </div>
  );
};

export const Dashboard = ({ s }) => {
  if (!s) return null;
  const tiles = [['Total leads', s.total, 'total'], ['New today', s.new_today, 'new-today'], ['Hot', s.hot, 'hot'], ['Warm', s.warm, 'warm'],
    ['Contacted', s.contacted, 'contacted'], ['Follow-ups due', s.follow_ups_due, 'followups'], ['Conversion', `${s.conversion_rate}%`, 'conversion'], ['Open opportunity', usd(s.opportunity_value), 'value']];
  return (
    <div className="space-y-4" data-testid="bf-dashboard">
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        {tiles.map(([label, v, id]) => (
          <div key={id} className="border border-white/10 p-4" data-testid={`bf-stat-${id}`}>
            <p className="text-[10px] uppercase tracking-[0.3em] text-zinc-500">{label}</p>
            <p className="text-2xl font-bold mt-2">{v}</p>
          </div>
        ))}
      </div>
      <div className="grid md:grid-cols-3 gap-3">
        <Bars title="Sales pipeline" rows={s.pipeline} testid="bf-pipeline" money />
        <Bars title="By platform" rows={s.by_platform} testid="bf-by-platform" />
        <Bars title="By tier" rows={s.by_tier} testid="bf-by-tier" />
        <Bars title="By country" rows={s.by_country} testid="bf-by-country" />
        <Bars title="By industry" rows={s.by_industry} testid="bf-by-industry" />
      </div>
    </div>
  );
};
