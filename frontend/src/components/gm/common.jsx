import React from 'react';

export const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

export const call = async (path, method = 'GET', body, isForm) => {
  const r = await fetch(`${API}${path}`, {
    method, credentials: 'include',
    headers: body && !isForm ? { 'Content-Type': 'application/json' } : undefined,
    body: body ? (isForm ? body : JSON.stringify(body)) : undefined,
  });
  const d = await r.json().catch(() => ({}));
  if (!r.ok) {
    const det = d.detail;
    const msg = typeof det === 'string' ? det : det?.message ? `${det.message}${det.reasons ? `: ${det.reasons.join('; ')}` : ''}${det.missing ? `: ${det.missing.join(', ')}` : ''}` : Array.isArray(det) ? det.map((x) => x.msg).join(', ') : 'Something went wrong';
    throw new Error(msg);
  }
  return d;
};

const TONE = {
  Live: 'bg-white text-black', Delayed: 'border border-white text-white', 'End of Day': 'border border-white/60 text-zinc-200',
  'Official Reference': 'border border-white/60 text-zinc-200', Indicative: 'border border-dashed border-white/50 text-zinc-300',
  Evaluated: 'border border-white/40 text-zinc-300', Historical: 'border border-white/30 text-zinc-400',
  Stale: 'border border-zinc-500 text-zinc-500 line-through decoration-zinc-600', Unavailable: 'bg-zinc-900 text-zinc-500',
  Sandbox: 'border border-dashed border-white text-white', 'Partner Onboarding': 'border border-white/30 text-zinc-400',
};

export const Status = ({ s, testid }) => (
  <span data-testid={testid} className={`inline-block font-mono text-[10px] uppercase tracking-wider px-1.5 py-0.5 whitespace-nowrap ${TONE[s] || 'border border-white/30 text-zinc-300'}`}>{s}</span>
);

export const Gap = ({ g, i }) => (
  <div className="border border-dashed border-white/15 p-3 text-xs" data-testid={`gap-${i}`}>
    <div className="flex items-center gap-2"><Status s="Unavailable" /><span className="text-zinc-300">{g.section}</span></div>
    <p className="text-zinc-500 mt-1">{g.reason}. <span className="text-zinc-400">Needed: {g.needed}.</span></p>
  </div>
);

export const Source = ({ children }) => <p className="text-[10px] font-mono text-zinc-500 mt-1">{children}</p>;

export const fmtNum = (v, unit) => {
  if (v === null || v === undefined) return '—';
  if (unit === 'USD') return Math.abs(v) >= 1e9 ? `$${(v / 1e9).toFixed(1)}B` : `$${(v / 1e6).toFixed(1)}M`;
  return Number(v).toLocaleString('en-US', { maximumFractionDigits: 4 });
};

export const major = (minor, ccy, units = 2) => `${(minor / 10 ** units).toLocaleString('en-US', { minimumFractionDigits: units, maximumFractionDigits: units })} ${ccy}`;

export const SimBanner = () => (
  <div className="border border-dashed border-white p-3 text-xs font-mono uppercase tracking-wider text-white" data-testid="simulated-banner">
    Sandbox — simulated provider. No real money moves. Live routes need a contracted, licensed partner.
  </div>
);
