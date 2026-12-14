import React, { useCallback, useEffect, useState } from 'react';
import { toast } from 'sonner';
import { Loader2, Search } from 'lucide-react';
import { call, money } from './api';

const Sel = ({ value, onChange, options, placeholder, testid }) => (
  <select value={value} onChange={(e) => onChange(e.target.value)} className="bg-black border border-white/20 h-9 px-2 text-xs" data-testid={testid}>
    <option value="">{placeholder}</option>
    {options.map((o) => <option key={o} value={o}>{o}</option>)}
  </select>
);
const CHECK = { verified: 'verified on source page', unverified: 'NOT found on source page', unreachable: 'site unreachable' };

const Research = ({ opts, onQueued }) => {
  const [f, setF] = useState({ category: 'Venture Capital', industry: opts.industries[0], continent: '', country: '', city: '', amount_usd: '', count: 5 });
  const go = async () => {
    try {
      await call('/vault/admin/research', 'POST', { ...f, continent: f.continent || null, country: f.country || null, city: f.city || null,
        amount_usd: f.amount_usd ? Number(f.amount_usd) : null, count: Number(f.count) });
      toast.success('AI research started — results land in the review queue in a few minutes'); onQueued();
    } catch (e) { toast.error(e.message); }
  };
  return (
    <div className="flex flex-wrap gap-2 items-center" data-testid="vault-research-form">
      <Sel value={f.category} onChange={(v) => setF({ ...f, category: v })} options={opts.categories} placeholder="Category" testid="vault-research-category" />
      <Sel value={f.industry} onChange={(v) => setF({ ...f, industry: v })} options={opts.industries} placeholder="Industry" testid="vault-research-industry" />
      <Sel value={f.continent} onChange={(v) => setF({ ...f, continent: v })} options={opts.continents} placeholder="Any continent" testid="vault-research-continent" />
      <input value={f.country} onChange={(e) => setF({ ...f, country: e.target.value })} placeholder="Country" className="bg-black border border-white/20 h-9 px-2 text-xs w-28" data-testid="vault-research-country" />
      <input value={f.city} onChange={(e) => setF({ ...f, city: e.target.value })} placeholder="City" className="bg-black border border-white/20 h-9 px-2 text-xs w-28" data-testid="vault-research-city" />
      <input type="number" value={f.amount_usd} onChange={(e) => setF({ ...f, amount_usd: e.target.value })} placeholder="Raise $" className="bg-black border border-white/20 h-9 px-2 text-xs w-28 font-mono" data-testid="vault-research-amount" />
      <Sel value={String(f.count)} onChange={(v) => setF({ ...f, count: v })} options={['3', '5', '10']} placeholder="How many" testid="vault-research-count" />
      <button type="button" onClick={go} className="bg-white text-black px-4 h-9 text-[11px] uppercase tracking-[0.2em] font-semibold" data-testid="vault-research-start">Find with AI</button>
    </div>
  );
};

const DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];
const Schedules = ({ opts }) => {
  const [list, setList] = useState([]);
  const [f, setF] = useState({ category: 'Venture Capital', industry: opts.industries[0], continent: '', country: '', city: '', count: 5, frequency: 'weekly', weekday: 0 });
  const load = useCallback(() => call('/vault/admin/schedules').then((d) => setList(d.schedules)).catch(() => {}), []);
  useEffect(() => { load(); }, [load]);
  const add = async () => {
    try { await call('/vault/admin/schedules', 'POST', { ...f, continent: f.continent || null, country: f.country || null, city: f.city || null, count: Number(f.count), weekday: Number(f.weekday) }); toast.success('Research scheduled'); load(); }
    catch (e) { toast.error(e.message); }
  };
  return (
    <div className="space-y-2" data-testid="vault-schedules">
      <p className="text-[10px] uppercase tracking-[0.3em] text-zinc-500">Scheduled AI research (runs 6:00am New York)</p>
      <div className="flex flex-wrap gap-2 items-center">
        <Sel value={f.category} onChange={(v) => setF({ ...f, category: v })} options={opts.categories} placeholder="Category" testid="vault-sched-category" />
        <Sel value={f.industry} onChange={(v) => setF({ ...f, industry: v })} options={opts.industries} placeholder="Industry" testid="vault-sched-industry" />
        <Sel value={f.continent} onChange={(v) => setF({ ...f, continent: v })} options={opts.continents} placeholder="Any continent" testid="vault-sched-continent" />
        <input value={f.country} onChange={(e) => setF({ ...f, country: e.target.value })} placeholder="Country" className="bg-black border border-white/20 h-9 px-2 text-xs w-28" data-testid="vault-sched-country" />
        <Sel value={f.frequency} onChange={(v) => setF({ ...f, frequency: v })} options={['weekly', 'monthly']} placeholder="Frequency" testid="vault-sched-frequency" />
        {f.frequency === 'weekly' && (
          <select value={f.weekday} onChange={(e) => setF({ ...f, weekday: e.target.value })} className="bg-black border border-white/20 h-9 px-2 text-xs" data-testid="vault-sched-weekday">
            {DAYS.map((d, i) => <option key={d} value={i}>{d}</option>)}
          </select>
        )}
        <Sel value={String(f.count)} onChange={(v) => setF({ ...f, count: v })} options={['3', '5', '10']} placeholder="How many" testid="vault-sched-count" />
        <button type="button" onClick={add} className="border border-white px-4 h-9 text-[11px] uppercase tracking-[0.2em]" data-testid="vault-sched-add">Schedule</button>
      </div>
      {list.map((s) => (
        <div key={s.schedule_id} className="flex flex-wrap gap-3 text-xs text-zinc-400" data-testid={`vault-sched-${s.schedule_id}`}>
          <span className="text-white">{s.category} · {s.industry}{s.continent ? ` · ${s.continent}` : ''}{s.country ? ` · ${s.country}` : ''}</span>
          <span>{s.frequency === 'weekly' ? `every ${DAYS[s.weekday]}` : '1st of each month'} · {s.count} per run · last run {s.last_run_at ? new Date(s.last_run_at).toLocaleDateString() : 'never'}</span>
          <button type="button" onClick={() => call(`/vault/admin/schedules/${s.schedule_id}`, 'DELETE').then(load)} className="underline" data-testid={`vault-sched-stop-${s.schedule_id}`}>Stop</button>
        </div>
      ))}
    </div>
  );
};

const Row = ({ p, onSet, onReverify }) => (
  <div className="border border-white/10 p-4 text-xs" data-testid={`vault-admin-provider-${p.provider_id}`}>
    <div className="flex flex-wrap items-center gap-3">
      <span className="text-sm text-white font-semibold">{p.name}</span>
      <span className="text-zinc-400">{p.category} · {p.hq_city || '—'}, {p.hq_country || '—'}</span>
      <span className="font-mono text-zinc-400">{money(p.check_min_usd)} – {money(p.check_max_usd)}</span>
      <span className="ml-auto uppercase tracking-[0.2em] text-[10px]" data-testid={`vault-admin-status-${p.provider_id}`}>{p.status.replace('_', ' ')}</span>
    </div>
    <p className="text-zinc-500 mt-1">{(p.industries || []).join(', ')} · {(p.continents || []).join(', ')}{p.countries?.length ? ` · ${p.countries.slice(0, 6).join(', ')}` : ''}</p>
    <div className="mt-2 grid md:grid-cols-2 gap-1">
      <a href={p.website} target="_blank" rel="noreferrer" className="underline truncate">{p.website}</a>
      {Object.entries(p.contact || {}).map(([k, v]) => (
        <span key={k} className="truncate">{k.replace('_', ' ')}: {v.value}{p.checks?.[k] ? <em className={p.checks[k] === 'verified' ? ' text-white' : ' text-zinc-500'}> ({CHECK[p.checks[k]]})</em> : null}
          {v.source && <a href={v.source} target="_blank" rel="noreferrer" className="underline ml-1 text-zinc-500">source</a>}</span>
      ))}
      {p.checks?.email_domain && <span className="text-zinc-500">email domain {p.checks.email_domain}</span>}
    </div>
    <div className="mt-3 flex gap-3">
      {p.status !== 'approved' && <button type="button" onClick={() => onSet(p, 'approved')} className="underline text-white" data-testid={`vault-admin-approve-${p.provider_id}`}>Approve for matching</button>}
      {p.status !== 'rejected' && <button type="button" onClick={() => onSet(p, 'rejected')} className="underline text-zinc-400" data-testid={`vault-admin-reject-${p.provider_id}`}>Reject</button>}
      <button type="button" onClick={() => onReverify(p)} className="underline text-zinc-400" data-testid={`vault-admin-reverify-${p.provider_id}`}>Re-check sources</button>
    </div>
  </div>
);

export const VaultAdmin = () => {
  const [opts, setOpts] = useState(null);
  const [flt, setFlt] = useState({ status: 'pending_review', category: '', industry: '', continent: '', country: '', city: '', q: '' });
  const [data, setData] = useState(null);
  const [jobs, setJobs] = useState([]);
  const [intros, setIntros] = useState([]);
  const load = useCallback(() => {
    const qs = new URLSearchParams(Object.entries(flt).filter(([, v]) => v)).toString();
    return Promise.all([call(`/vault/admin/providers?${qs}`), call('/vault/admin/jobs'), call('/vault/admin/intros')])
      .then(([p, j, i]) => { setData(p); setJobs(j.jobs); setIntros(i.intros.filter((x) => x.status === 'requested')); }).catch((e) => toast.error(e.message));
  }, [flt]);
  useEffect(() => { call('/vault/options').then(setOpts); }, []);
  useEffect(() => { load(); }, [load]);
  useEffect(() => { if (!jobs.some((j) => ['queued', 'running'].includes(j.status))) return undefined; const t = setInterval(load, 8000); return () => clearInterval(t); }, [jobs, load]);
  const setStatus = async (p, status) => { try { await call(`/vault/admin/providers/${p.provider_id}`, 'PATCH', { status }); load(); } catch (e) { toast.error(e.message); } };
  const reverify = async (p) => { try { await call(`/vault/admin/providers/${p.provider_id}/reverify`, 'POST'); toast.success('Sources re-checked'); load(); } catch (e) { toast.error(e.message); } };
  const decide = async (i, decision) => { try { await call(`/vault/admin/intros/${i.intro_id}`, 'POST', { decision }); load(); } catch (e) { toast.error(e.message); } };
  if (!opts || !data) return <Loader2 className="w-5 h-5 animate-spin" />;
  const c = data.counts || {};
  return (
    <section className="border border-white/15 p-6 mb-8 space-y-6" data-testid="vault-admin">
      <div className="flex flex-wrap items-baseline gap-4">
        <h3 className="text-lg font-bold">Investor Vault</h3>
        <span className="font-mono text-xs text-zinc-400" data-testid="vault-admin-counts">{c.approved || 0} approved · {c.pending_review || 0} to review · {c.rejected || 0} rejected</span>
      </div>
      <Research opts={opts} onQueued={load} />
      <Schedules opts={opts} />
      {jobs.length > 0 && (
        <div className="text-[11px] text-zinc-500 space-y-1" data-testid="vault-admin-jobs">
          {jobs.slice(0, 4).map((j) => <p key={j.job_id}>{j.request.category} · {j.request.industry}{j.request.continent ? ` · ${j.request.continent}` : ''}{j.request.country ? ` · ${j.request.country}` : ''} — {j.status}{j.status === 'running' && <Loader2 className="inline w-3 h-3 ml-1 animate-spin" />}{j.added != null ? ` · ${j.added} added` : ''}{j.error ? ` · ${j.error}` : ''}</p>)}
        </div>
      )}
      {intros.length > 0 && (
        <div className="space-y-2" data-testid="vault-admin-intros">
          <p className="text-[10px] uppercase tracking-[0.3em] text-zinc-500">Introduction requests</p>
          {intros.map((i) => (
            <div key={i.intro_id} className="flex flex-wrap items-center gap-3 border border-white/10 px-3 py-2 text-xs">
              <span>{i.company} → {i.provider}</span><span className="font-mono text-zinc-400">fit {i.score}</span>
              <span className="ml-auto flex gap-3">
                <button type="button" onClick={() => decide(i, 'approved')} className="underline text-white" data-testid={`vault-intro-approve-${i.intro_id}`}>Approve & share contact</button>
                <button type="button" onClick={() => decide(i, 'declined')} className="underline text-zinc-400" data-testid={`vault-intro-decline-${i.intro_id}`}>Decline</button>
              </span>
            </div>
          ))}
        </div>
      )}
      <div className="flex flex-wrap gap-2 items-center" data-testid="vault-admin-filters">
        <Search size={14} className="text-zinc-500" />
        <Sel value={flt.status} onChange={(v) => setFlt({ ...flt, status: v })} options={['pending_review', 'approved', 'rejected']} placeholder="All statuses" testid="vault-filter-status" />
        <Sel value={flt.category} onChange={(v) => setFlt({ ...flt, category: v })} options={opts.categories} placeholder="All categories" testid="vault-filter-category" />
        <Sel value={flt.industry} onChange={(v) => setFlt({ ...flt, industry: v })} options={opts.industries} placeholder="All industries" testid="vault-filter-industry" />
        <Sel value={flt.continent} onChange={(v) => setFlt({ ...flt, continent: v })} options={opts.continents} placeholder="All continents" testid="vault-filter-continent" />
        {['country', 'city', 'q'].map((k) => (
          <input key={k} value={flt[k]} onChange={(e) => setFlt({ ...flt, [k]: e.target.value })} placeholder={k === 'q' ? 'Name' : k[0].toUpperCase() + k.slice(1)}
            className="bg-black border border-white/20 h-9 px-2 text-xs w-28" data-testid={`vault-filter-${k}`} />
        ))}
      </div>
      <div className="space-y-2">
        {data.providers.length === 0 && <p className="text-xs text-zinc-500" data-testid="vault-admin-empty">No providers match these filters.</p>}
        {data.providers.map((p) => <Row key={p.provider_id} p={p} onSet={setStatus} onReverify={reverify} />)}
      </div>
    </section>
  );
};
