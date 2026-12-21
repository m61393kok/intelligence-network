import React, { useEffect, useState } from 'react';
import { toast } from 'sonner';
import { call } from '../gm/common';
import { inp } from '../svc/Shell';

const LIST = ['keywords', 'industries', 'countries', 'languages'];
const EMPTY = { name: '', company_name: 'Wall Street Terminal', website: 'https://wallstreetterminal.tv', products: '', keywords: [], target_customers: '', industries: [], countries: [], min_value_usd: 0, platforms: ['web', 'ted', 'contracts_finder'], leads_per_run: 25, frequency: 'daily', languages: ['English'], alert_min_score: 85, active: true };
const Field = ({ label, children }) => <label className="block"><span className="block text-[10px] uppercase tracking-[0.25em] text-zinc-500 mb-1">{label}</span>{children}</label>;

export const ProfileForm = ({ profile, sources, onSaved }) => {
  const [f, setF] = useState(EMPTY);
  useEffect(() => { setF(profile ? { ...EMPTY, ...profile } : EMPTY); }, [profile]);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.type === 'number' ? Number(e.target.value) : e.target.value });
  const setList = (k) => (e) => setF({ ...f, [k]: e.target.value.split(',').map((x) => x.trimStart()) });
  const toggle = (id) => setF({ ...f, platforms: f.platforms.includes(id) ? f.platforms.filter((p) => p !== id) : [...f.platforms, id] });
  const save = (e) => {
    e.preventDefault();
    const body = { ...f };
    LIST.forEach((k) => { body[k] = (f[k] || []).map((x) => x.trim()).filter(Boolean); });
    ['profile_id', 'created_at', 'last_run_at', 'deleted'].forEach((k) => delete body[k]);
    (profile ? call(`/buyer-finder/profiles/${profile.profile_id}`, 'PUT', body) : call('/buyer-finder/profiles', 'POST', body))
      .then((p) => { toast.success('Search profile saved'); onSaved(p); }).catch((err) => toast.error(err.message));
  };
  return (
    <form onSubmit={save} className="grid md:grid-cols-2 gap-4" data-testid="bf-profile-form">
      <Field label="Profile name"><input required value={f.name} onChange={set('name')} className={inp} data-testid="bf-name" /></Field>
      <Field label="Company name"><input required value={f.company_name} onChange={set('company_name')} className={inp} data-testid="bf-company" /></Field>
      <Field label="Website"><input value={f.website} onChange={set('website')} className={inp} data-testid="bf-website" /></Field>
      <Field label="Target customers"><input value={f.target_customers} onChange={set('target_customers')} className={inp} placeholder="e.g. mid-size logistics firms, city councils" data-testid="bf-customers" /></Field>
      <div className="md:col-span-2"><Field label="Products and services"><textarea required rows={3} value={f.products} onChange={set('products')} className={`${inp} h-auto py-2`} data-testid="bf-products" /></Field></div>
      {LIST.map((k) => <Field key={k} label={`${k} (comma separated)`}><input value={(f[k] || []).join(',')} onChange={setList(k)} className={inp} data-testid={`bf-${k}`} /></Field>)}
      <Field label="Minimum deal value (USD)"><input type="number" min="0" value={f.min_value_usd} onChange={set('min_value_usd')} className={inp} data-testid="bf-min-value" /></Field>
      <Field label="Leads per run"><input type="number" min="1" max="200" value={f.leads_per_run} onChange={set('leads_per_run')} className={inp} data-testid="bf-leads-per-run" /></Field>
      <Field label="Search frequency">
        <select value={f.frequency} onChange={set('frequency')} className={inp} data-testid="bf-frequency">{['hourly', 'daily', 'weekly', 'manual'].map((x) => <option key={x} value={x}>{x}</option>)}</select>
      </Field>
      <Field label="Email me leads scoring at least"><input type="number" min="40" max="100" value={f.alert_min_score} onChange={set('alert_min_score')} className={inp} data-testid="bf-alert-score" /></Field>
      <div className="md:col-span-2">
        <span className="block text-[10px] uppercase tracking-[0.25em] text-zinc-500 mb-2">Sources</span>
        <div className="flex flex-wrap gap-2">
          {sources.map((s) => (
            <button key={s.id} type="button" onClick={() => toggle(s.id)} title={s.needs || s.note} data-testid={`bf-source-${s.id}`}
              className={`px-3 h-9 text-xs border transition-colors ${f.platforms.includes(s.id) ? 'bg-white text-black border-white' : 'border-white/20 text-zinc-300'}`}>
              {s.label}{!s.ready && ' · needs setup'}
            </button>
          ))}
        </div>
      </div>
      <button type="submit" className="md:col-span-2 bg-white text-black h-11 text-[11px] uppercase tracking-[0.3em] font-semibold" data-testid="bf-profile-save">Save search profile</button>
    </form>
  );
};

export const SourcesPanel = ({ sources }) => (
  <div className="grid md:grid-cols-2 gap-3" data-testid="bf-sources">
    {sources.map((s) => (
      <div key={s.id} className="border border-white/10 p-4" data-testid={`bf-source-status-${s.id}`}>
        <div className="flex items-center justify-between gap-3">
          <p className="text-white text-sm font-semibold">{s.label}</p>
          <span className={`text-[10px] uppercase tracking-[0.2em] px-2 py-1 ${s.ready ? 'bg-white text-black' : 'border border-white/30 text-zinc-400'}`}>{s.ready ? 'Working' : 'Needs credentials'}</span>
        </div>
        <p className="text-xs text-zinc-500 mt-2">{s.note}</p>
        {!s.ready && <p className="text-xs text-zinc-300 mt-2">Needs: {s.needs}</p>}
      </div>
    ))}
    <div className="border border-white/10 p-4 md:col-span-2">
      <p className="text-white text-sm font-semibold">LinkedIn, Facebook, Instagram, TikTok</p>
      <p className="text-xs text-zinc-500 mt-2">These platforms don't permit searching other people's posts. Paste a post link (and its text if it needs a login) under "Add a post" and the AI will qualify and score it.</p>
    </div>
  </div>
);
