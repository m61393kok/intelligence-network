import React, { useCallback, useEffect, useState } from 'react';
import { toast } from 'sonner';
import { call } from '../gm/common';
import { inp } from './Shell';

export const CommodityTicker = () => {
  const [d, setD] = useState(null);
  useEffect(() => {
    const load = () => call('/commodities/prices').then(setD).catch(() => {});
    load();
    const t = setInterval(() => { if (!document.hidden) load(); }, 120000);
    return () => clearInterval(t);
  }, []);
  if (!d?.items?.length) return null;
  return (
    <section className="mt-12" data-testid="commodity-prices">
      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-px bg-white/10 border border-white/10">
        {d.items.map((c) => (
          <div key={c.symbol} className="bg-black p-4" data-testid={`commodity-price-${c.symbol.replace('=F', '')}`}>
            <p className="text-xs text-zinc-400">{c.name}</p>
            <p className="font-mono text-xl mt-1">{c.price != null ? c.price.toLocaleString('en-US', { maximumFractionDigits: 2 }) : '—'}</p>
            <p className="font-mono text-[11px] mt-1 text-zinc-400">{c.change_pct != null ? `${c.change_pct > 0 ? '▲ +' : '▼ '}${c.change_pct}%` : ''} <span className="text-zinc-600">{c.status}</span></p>
            <p className="text-[10px] text-zinc-600 mt-1">{c.unit}</p>
          </div>
        ))}
      </div>
      <p className="text-[10px] text-zinc-600 mt-2">{d.source}{d.items[0]?.as_of ? ` · as of ${new Date(d.items[0].as_of).toLocaleString()}` : ''}</p>
    </section>
  );
};

const BLANK = { title: '', client: '', sector: 'Government', challenge: '', solution: '', results: '', year: new Date().getFullYear() };

export const CaseStudies = ({ isAdmin }) => {
  const [items, setItems] = useState([]);
  const [f, setF] = useState(BLANK);
  const load = useCallback(() => call('/agency/case-studies').then((d) => setItems(d.items)).catch(() => {}), []);
  useEffect(() => { load(); }, [load]);
  const add = async () => {
    try { await call('/agency/admin/case-studies', 'POST', { ...f, year: Number(f.year), results: f.results.split('\n').filter((x) => x.trim()) }); setF(BLANK); toast.success('Case study published'); load(); }
    catch (e) { toast.error(e.message); }
  };
  if (!items.length && !isAdmin) return null;
  return (
    <section className="mt-16" data-testid="agency-case-studies">
      <h2 className="text-[11px] uppercase tracking-[0.35em] text-zinc-400">Case studies</h2>
      <div className="grid md:grid-cols-2 gap-4 mt-6">
        {items.map((c) => (
          <article key={c.case_id} className="border border-white/15 p-6" data-testid={`case-study-${c.case_id}`}>
            <p className="text-[10px] uppercase tracking-[0.3em] text-zinc-500">{c.sector} · {c.client} · {c.year}</p>
            <h3 className="text-lg font-semibold mt-2">{c.title}</h3>
            <p className="text-sm text-zinc-400 mt-3"><span className="text-zinc-500">Challenge: </span>{c.challenge}</p>
            <p className="text-sm text-zinc-400 mt-2"><span className="text-zinc-500">What we built: </span>{c.solution}</p>
            <ul className="mt-3 space-y-1">{c.results.map((r) => <li key={r} className="text-sm text-white">— {r}</li>)}</ul>
            {isAdmin && <button type="button" onClick={() => call(`/agency/admin/case-studies/${c.case_id}`, 'DELETE').then(load)} className="mt-3 text-xs underline text-zinc-500" data-testid={`case-study-remove-${c.case_id}`}>Remove</button>}
          </article>
        ))}
      </div>
      {isAdmin && (
        <div className="mt-6 border border-white/30 p-5 grid sm:grid-cols-2 gap-3" data-testid="case-study-admin">
          <p className="sm:col-span-2 text-xs text-zinc-400">Admin · add a real project (hidden from visitors until the first one is published)</p>
          <input value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} placeholder="Title" className={inp} data-testid="case-study-title" />
          <input value={f.client} onChange={(e) => setF({ ...f, client: e.target.value })} placeholder="Client (or 'A national tax agency')" className={inp} data-testid="case-study-client" />
          <select value={f.sector} onChange={(e) => setF({ ...f, sector: e.target.value })} className={inp} data-testid="case-study-sector">{['Government', 'Business', 'Non-profit'].map((s) => <option key={s}>{s}</option>)}</select>
          <input type="number" value={f.year} onChange={(e) => setF({ ...f, year: e.target.value })} className={inp} data-testid="case-study-year" />
          <textarea value={f.challenge} onChange={(e) => setF({ ...f, challenge: e.target.value })} rows={3} placeholder="Challenge" className="bg-black border border-white/20 p-2 text-sm" data-testid="case-study-challenge" />
          <textarea value={f.solution} onChange={(e) => setF({ ...f, solution: e.target.value })} rows={3} placeholder="What we built" className="bg-black border border-white/20 p-2 text-sm" data-testid="case-study-solution" />
          <textarea value={f.results} onChange={(e) => setF({ ...f, results: e.target.value })} rows={3} placeholder="Results, one per line (e.g. Cut processing time from 10 days to 2)" className="sm:col-span-2 bg-black border border-white/20 p-2 text-sm" data-testid="case-study-results" />
          <button type="button" onClick={add} className="bg-white text-black h-10 px-5 text-[11px] uppercase tracking-[0.2em] font-semibold sm:w-fit" data-testid="case-study-add">Publish case study</button>
        </div>
      )}
    </section>
  );
};
