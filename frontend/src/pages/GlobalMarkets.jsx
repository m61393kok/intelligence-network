import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Globe2, Search, Building2 } from 'lucide-react';
import { GlobalOutlook } from '../components/gm/Business';
import DashboardLayout from '../components/layout/DashboardLayout';
import { call, Status } from '../components/gm/common';

const REGIONS = [['', 'All'], ['002', 'Africa'], ['142', 'Asia'], ['150', 'Europe'], ['009', 'Oceania']];

const CountryRow = ({ c }) => (
  <Link to={`/global-markets/${c.slug}`} data-testid={`gm-country-${c.slug}`} className="border border-white/10 p-4 hover:border-white/50 transition-colors flex flex-col gap-2">
    <div className="flex items-baseline justify-between gap-2">
      <span className="font-semibold text-white">{c.name}</span>
      <span className="font-mono text-[10px] text-zinc-500">{c.iso3 || '—'} · {c.m49}</span>
    </div>
    <span className="text-xs text-zinc-500">{c.subregion}{c.intermediate ? ` · ${c.intermediate}` : ''} · {(c.currencies || []).join(', ') || 'No ISO 4217 currency'}</span>
    <div className="flex flex-wrap gap-1">
      {[['EQ', c.coverage.equities], ['FX', c.coverage.fx], ['ECON', c.coverage.economics]].map(([k, s]) => (
        <span key={k} className="flex items-center gap-1 text-[9px] font-mono text-zinc-500">{k}<Status s={s} /></span>
      ))}
    </div>
  </Link>
);

export default function GlobalMarkets() {
  const [q, setQ] = useState('');
  const [region, setRegion] = useState('');
  const [data, setData] = useState(null);
  useEffect(() => {
    const t = setTimeout(() => call(`/gm/countries?q=${encodeURIComponent(q)}&region=${region}`).then(setData).catch(() => setData({ countries: [], organizations: [] })), 200);
    return () => clearTimeout(t);
  }, [q, region]);
  return (
    <DashboardLayout>
      <div className="p-6 sm:p-10 max-w-7xl" data-testid="global-markets-page">
        <p className="text-[10px] uppercase tracking-[0.4em] text-zinc-500 flex items-center gap-2"><Globe2 className="w-3.5 h-3.5" />Global Markets</p>
        <h1 className="text-4xl sm:text-5xl font-bold tracking-tight mt-3">Africa, Asia, Europe & Oceania.</h1>
        <p className="text-zinc-400 mt-3 max-w-3xl text-sm">Every country or area in the UN M49 roster for these regions, with sourced, time-stamped market data and visible coverage gaps. {data?.roster && <span className="text-zinc-500">Roster: {data.roster.source} — retrieved {data.roster.retrieved_at}.</span>}</p>
        <Link to="/global-markets/au" data-testid="gm-australia-feature" className="mt-8 block border border-white p-6 hover:bg-white hover:text-black transition-colors group">
          <p className="text-[10px] uppercase tracking-[0.35em] text-zinc-500 group-hover:text-zinc-600">Featured market · Oceania</p>
          <p className="text-2xl font-bold mt-1">Australia →</p>
          <p className="text-sm text-zinc-400 group-hover:text-zinc-700">ASX proxy, AUD reference rates, RBA-era macro series and Australian market news.</p>
        </Link>
        <GlobalOutlook />
        <div className="flex flex-col sm:flex-row gap-3 mt-8">
          <div className="relative flex-1">
            <Search className="w-4 h-4 absolute left-3 top-3 text-zinc-500" />
            <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search by name, ISO code, M49 code or currency" data-testid="gm-search-input"
              className="w-full bg-black border border-white/20 h-10 pl-9 pr-3 text-sm outline-none focus:border-white" />
          </div>
          <div className="flex flex-wrap gap-1">
            {REGIONS.map(([k, l]) => (
              <button key={k || 'all'} onClick={() => setRegion(k)} data-testid={`gm-region-${l.toLowerCase()}`}
                className={`px-3 h-10 text-[11px] uppercase tracking-[0.15em] border transition-colors ${region === k ? 'bg-white text-black border-white' : 'border-white/20 text-zinc-300 hover:text-white'}`}>{l}</button>
            ))}
          </div>
        </div>
        {data?.organizations?.length > 0 && (
          <div className="mt-6 space-y-2">
            {data.organizations.map((o) => (
              <Link key={o.app_id} to={`/global-markets/org/${o.app_id}`} data-testid={`gm-org-${o.slug}`} className="flex flex-wrap items-center gap-3 border border-dashed border-white/30 p-4 hover:border-white">
                <Building2 className="w-4 h-4" /><span className="font-semibold">{o.name}</span>
                <span className="text-[10px] uppercase tracking-[0.25em] border border-white/40 px-2 py-0.5">{o.label}</span>
                <span className="text-xs text-zinc-500">{o.region} · Verification: {o.verification_status} · not an official country code</span>
              </Link>
            ))}
          </div>
        )}
        <p className="font-mono text-xs text-zinc-500 mt-6" data-testid="gm-count">{data ? `${data.countries.length} countries or areas` : 'Loading…'}</p>
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3 mt-3">{data?.countries.map((c) => <CountryRow key={c.m49} c={c} />)}</div>
      </div>
    </DashboardLayout>
  );
}
