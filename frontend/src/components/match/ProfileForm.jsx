import React, { useEffect, useState } from 'react';
import { toast } from 'sonner';
import { Loader2 } from 'lucide-react';
import { Input } from '../ui/input';
import { Textarea } from '../ui/textarea';
import { call } from './api';

const ROLES = [
  ['company', 'Company', 'I sell products or services and want capital, customers or listeners'],
  ['investor', 'Investor / Lender', 'I fund companies'],
  ['customer', 'Customer / Partner', 'I buy products or services for my business'],
];
const SEEKING = [['investors', 'Investors'], ['customers', 'Customers'], ['listeners', 'Podcast listeners']];
const EMPTY = { role: 'company', name: '', headline: '', about: '', sectors: [], stage: '', stages: [], amount_min: '', amount_max: '', region: '', website: '', seeking: ['investors', 'customers', 'listeners'], project_tier: '' };
const TIERS = [['seeker_1', '$1M – $5M', '$2,500/mo or $25,000/yr', 1000000, 5000000], ['seeker_2', '$5M – $50M', '$4,500/mo or $45,000/yr', 5000001, 50000000]];

const Chip = ({ on, onClick, children, testid }) => (
  <button type="button" onClick={onClick} data-testid={testid}
    className={`px-3 py-1.5 text-[11px] uppercase tracking-[0.15em] border transition-colors ${on ? 'bg-white text-black border-white' : 'border-white/25 text-zinc-300 hover:border-white'}`}>{children}</button>
);

const Field = ({ label, children }) => (
  <label className="block"><span className="block text-[10px] uppercase tracking-[0.3em] text-zinc-500 mb-2">{label}</span>{children}</label>
);

const toggle = (list, v, max = 99) => (list.includes(v) ? list.filter((x) => x !== v) : list.length < max ? [...list, v] : list);

export const ProfileForm = ({ profile, options, onSaved, companyOnly }) => {
  const [f, setF] = useState(EMPTY);
  const [busy, setBusy] = useState(false);
  useEffect(() => { if (profile) setF({ ...EMPTY, ...profile, stage: profile.stage || '', website: profile.website || '', amount_min: profile.amount_min || '', amount_max: profile.amount_max || '', project_tier: profile.project_tier || '' }); }, [profile]);
  const set = (k, v) => setF((p) => ({ ...p, [k]: v }));
  const isCo = f.role === 'company';

  const save = async (e) => {
    e.preventDefault();
    setBusy(true);
    const amt = (v) => Math.round(Number(v) || 0);
    const body = { ...f, amount_min: amt(isCo ? f.amount_max : f.amount_min), amount_max: amt(f.amount_max), website: f.website || null, stage: isCo ? f.stage || null : null, project_tier: isCo ? f.project_tier || null : null };
    try {
      const saved = await call('/match/profile', 'PUT', body);
      toast.success(companyOnly || isCo ? 'Profile saved' : 'Profile saved — finding your matches');
      onSaved(saved);
    } catch (err) { toast.error(err.message); } finally { setBusy(false); }
  };

  return (
    <form onSubmit={save} className="space-y-8 max-w-3xl" data-testid="match-profile-form">
      <Field label="I am a">
        <div className="grid sm:grid-cols-3 gap-2">
          {ROLES.filter(([k]) => !companyOnly || k === 'company').map(([k, label, hint]) => (
            <button type="button" key={k} onClick={() => set('role', k)} data-testid={`profile-role-${k}`}
              className={`text-left p-4 border transition-colors ${f.role === k ? 'bg-white text-black border-white' : 'border-white/20 hover:border-white/60'}`}>
              <span className="block font-semibold text-sm">{label}</span>
              <span className={`block text-xs mt-1 ${f.role === k ? 'text-zinc-600' : 'text-zinc-500'}`}>{hint}</span>
            </button>
          ))}
        </div>
      </Field>
      <div className="grid sm:grid-cols-2 gap-5">
        <Field label={isCo ? 'Company name' : 'Firm or business name'}><Input value={f.name} onChange={(e) => set('name', e.target.value)} required data-testid="profile-name-input" className="rounded-none bg-black border-white/20" /></Field>
        <Field label="Website (optional)"><Input value={f.website} onChange={(e) => set('website', e.target.value)} placeholder="https://" data-testid="profile-website-input" className="rounded-none bg-black border-white/20" /></Field>
      </div>
      <Field label="Headline"><Input value={f.headline} onChange={(e) => set('headline', e.target.value)} maxLength={140} required data-testid="profile-headline-input" className="rounded-none bg-black border-white/20" placeholder={isCo ? 'AI bookkeeping for mid-size retailers' : 'What you look for, in one line'} /></Field>
      <Field label={isCo ? 'Products & services, traction' : f.role === 'investor' ? 'Investment thesis' : 'What you need'}>
        <Textarea value={f.about} onChange={(e) => set('about', e.target.value)} maxLength={1200} rows={5} required data-testid="profile-about-input" className="rounded-none bg-black border-white/20" />
      </Field>
      <Field label="Sectors (up to 5)">
        <div className="flex flex-wrap gap-2">{options.sectors.map((s) => <Chip key={s} on={f.sectors.includes(s)} onClick={() => set('sectors', toggle(f.sectors, s, 5))} testid={`profile-sector-${s}`}>{s}</Chip>)}</div>
      </Field>
      <Field label={isCo ? 'Stage' : 'Stages you work with'}>
        <div className="flex flex-wrap gap-2">{options.stages.map((s) => (
          <Chip key={s} on={isCo ? f.stage === s : f.stages.includes(s)} onClick={() => (isCo ? set('stage', s) : set('stages', toggle(f.stages, s)))} testid={`profile-stage-${s}`}>{s}</Chip>
        ))}</div>
      </Field>
      {isCo && (
        <Field label="Project range (sets your Capital Seeker plan)">
          <div className="grid sm:grid-cols-2 gap-2">
            {TIERS.map(([k, label, price, lo, hi]) => (
              <button type="button" key={k} onClick={() => { set('project_tier', k); const a = Number(f.amount_max); if (!a || a < lo || a > hi) set('amount_max', lo); }} data-testid={`profile-tier-${k}`}
                className={`text-left p-4 border transition-colors ${f.project_tier === k ? 'bg-white text-black border-white' : 'border-white/20 hover:border-white/60'}`}>
                <span className="block font-semibold text-sm">Project {label}</span>
                <span className={`block text-xs mt-1 font-mono ${f.project_tier === k ? 'text-zinc-600' : 'text-zinc-500'}`}>{price}</span>
              </button>
            ))}
          </div>
        </Field>
      )}
      <div className="grid sm:grid-cols-2 gap-5">
        {!isCo && <Field label={f.role === 'investor' ? 'Minimum check ($)' : 'Minimum budget ($)'}><Input type="number" min="0" value={f.amount_min} onChange={(e) => set('amount_min', e.target.value)} data-testid="profile-amount-min-input" className="rounded-none bg-black border-white/20 font-mono" /></Field>}
        <Field label={isCo ? 'Raising ($)' : f.role === 'investor' ? 'Maximum check ($)' : 'Maximum budget ($)'}><Input type="number" min="0" value={f.amount_max} onChange={(e) => set('amount_max', e.target.value)} data-testid="profile-amount-max-input" className="rounded-none bg-black border-white/20 font-mono" /></Field>
      </div>
      <Field label="Region">
        <div className="flex flex-wrap gap-2">{options.regions.map((r) => <Chip key={r} on={f.region === r} onClick={() => set('region', r)} testid={`profile-region-${r}`}>{r}</Chip>)}</div>
      </Field>
      {isCo && (
        <Field label="Match me with">
          <div className="flex flex-wrap gap-2">{SEEKING.map(([k, label]) => <Chip key={k} on={f.seeking.includes(k)} onClick={() => set('seeking', toggle(f.seeking, k))} testid={`profile-seeking-${k}`}>{label}</Chip>)}</div>
          <p className="text-xs text-zinc-500 mt-2">“Podcast listeners” lists you on the public Showcase page so listeners can follow you.</p>
        </Field>
      )}
      <button type="submit" disabled={busy || !f.sectors.length || !f.region || (isCo && (!f.stage || !f.project_tier))} data-testid="profile-save-btn"
        className="bg-white text-black px-8 h-12 text-xs uppercase tracking-[0.25em] font-semibold hover:bg-zinc-200 disabled:opacity-40 transition-colors flex items-center gap-2">
        {busy && <Loader2 className="w-4 h-4 animate-spin" />}{profile ? 'Update profile' : 'Create profile'}
      </button>
    </form>
  );
};
