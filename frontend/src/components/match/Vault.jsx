import React, { useCallback, useEffect, useState } from 'react';
import { toast } from 'sonner';
import { Loader2, Landmark as Vault, Lock, Mail, Phone, Globe, Check } from 'lucide-react';
import { call, money } from './api';

const range = (p) => (p.check_min_usd || p.check_max_usd ? `${money(p.check_min_usd)} – ${money(p.check_max_usd)}` : 'Check size not published');

const Contact = ({ c, checks }) => (
  <div className="mt-4 border-t border-white/10 pt-3 grid sm:grid-cols-2 gap-2 text-xs" data-testid="vault-contact">
    {c.email && <span className="flex items-center gap-2"><Mail size={12} />{c.email}{checks?.email === 'verified' && <Check size={12} className="text-white" />}</span>}
    {c.phone && <span className="flex items-center gap-2"><Phone size={12} />{c.phone}</span>}
    {c.person_name && <span>{c.person_name}{c.person_title ? `, ${c.person_title}` : ''}</span>}
    {c.contact_page && <a href={c.contact_page} target="_blank" rel="noreferrer" className="underline">Contact page</a>}
    {c.linkedin && <a href={c.linkedin} target="_blank" rel="noreferrer" className="underline">LinkedIn</a>}
  </div>
);

const Card = ({ m, onIntro }) => (
  <div className="border border-white/10 p-5" data-testid={`vault-match-${m.provider_id}`}>
    <div className="flex items-start justify-between gap-4">
      <div className="min-w-0">
        <p className="text-[10px] uppercase tracking-[0.3em] text-zinc-500">{m.category}{m.hq_city ? ` · ${m.hq_city}` : ''}{m.hq_country ? `, ${m.hq_country}` : ''}</p>
        <h3 className="text-lg font-semibold mt-1">{m.name}</h3>
      </div>
      <span className="font-mono text-2xl" data-testid={`vault-score-${m.provider_id}`}>{m.score}</span>
    </div>
    <p className="text-sm text-zinc-400 mt-2">{m.description}</p>
    <p className="font-mono text-xs text-zinc-500 mt-2">{range(m)} · {(m.industries || []).join(', ')}</p>
    <ul className="mt-3 flex flex-wrap gap-2">{m.reasons.map((r) => <li key={r} className="text-[11px] border border-white/15 px-2 py-1">{r}</li>)}</ul>
    <div className="mt-4 flex items-center gap-3">
      {m.website && <a href={m.website} target="_blank" rel="noreferrer" className="text-xs underline flex items-center gap-1"><Globe size={12} />Website</a>}
      {!m.intro_status && <button type="button" onClick={() => onIntro(m)} data-testid={`vault-intro-${m.provider_id}`} className="ml-auto bg-white text-black px-4 h-9 text-[11px] uppercase tracking-[0.2em] font-semibold hover:bg-zinc-200">Request introduction</button>}
      {m.intro_status === 'requested' && <span className="ml-auto text-xs text-zinc-400 flex items-center gap-1" data-testid={`vault-intro-pending-${m.provider_id}`}><Lock size={12} />Awaiting approval</span>}
      {m.intro_status === 'declined' && <button type="button" onClick={() => onIntro(m)} data-testid={`vault-intro-retry-${m.provider_id}`} className="ml-auto text-xs underline text-zinc-400 hover:text-white">Not approved · request again</button>}
    </div>
    {m.contact && <Contact c={m.contact} checks={m.contact_checks} />}
  </div>
);

export const VaultMatches = () => {
  const [list, setList] = useState(null);
  const load = useCallback(() => call('/vault/matches').then((d) => setList(d.matches)).catch((e) => { toast.error(e.message); setList([]); }), []);
  useEffect(() => { load(); }, [load]);
  const intro = async (m) => {
    try { await call(`/vault/providers/${m.provider_id}/intro`, 'POST', { note: '' }); toast.success('Introduction requested — contact details unlock once approved'); load(); }
    catch (e) { toast.error(e.message); }
  };
  return (
    <section data-testid="vault-matches">
      <div className="flex items-center gap-2 text-[10px] uppercase tracking-[0.4em] text-zinc-500"><Vault size={12} />Investor Vault</div>
      <p className="text-sm text-zinc-400 mt-2 max-w-2xl">Capital providers ranked by mutual fit with your industry, raise amount, stage and region. Contact details unlock after Wall Street Terminal approves the introduction.</p>
      {list === null ? <Loader2 className="w-5 h-5 animate-spin mt-6" /> : list.length === 0 ? (
        <p className="mt-6 text-sm text-zinc-500" data-testid="vault-empty">Our research team is sourcing capital providers that fit your raise — check back soon.</p>
      ) : <div className="grid lg:grid-cols-2 gap-4 mt-6">{list.map((m) => <Card key={m.provider_id} m={m} onIntro={intro} />)}</div>}
    </section>
  );
};
