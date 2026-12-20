import React, { useCallback, useEffect, useState } from 'react';
import { toast } from 'sonner';
import { Globe, Mail, Phone, MapPin, Loader2 } from 'lucide-react';
import { call } from '../gm/common';
import { Field, inp } from './Shell';
import { ServesPicker } from './CountryPicker';
import { QuoteDialog } from './QuoteDialog';

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;
const useCountryNames = () => {
  const [names, setNames] = useState([]);
  useEffect(() => { call('/gm/search-index').then((d) => setNames(d.countries.map((c) => c.name).sort((a, b) => a.localeCompare(b)))).catch(() => {}); }, []);
  return names;
};

export const track = (event, ids) => { if (ids.length) call('/directory/track', 'POST', { event, listing_ids: ids }).catch(() => {}); };

export const Banner = ({ b }) => (
  <a href={b.website || `mailto:${b.email}`} onClick={() => track(b.website ? 'website' : 'email', [b.listing_id])} target="_blank" rel="noopener noreferrer sponsored" className="block border border-white p-6 hover:bg-white hover:text-black transition-colors" data-testid={`directory-banner-${b.listing_id}`}>
    <p className="text-[10px] uppercase tracking-[0.35em] opacity-60">Sponsor · {b.category}</p>
    <p className="text-2xl font-bold mt-2">{b.name}</p>
    <p className="text-sm mt-1 opacity-80">{b.tagline}</p>
  </a>
);

export const Card = ({ l }) => (
  <article className={`p-6 border ${l.plan === 'listing' ? 'border-white/15' : 'border-white/60'}`} data-testid={`directory-listing-${l.listing_id}`}>
    <div className="flex items-start justify-between gap-3">
      <p className="text-[10px] uppercase tracking-[0.3em] text-zinc-500">{l.category}</p>
      <span className="flex gap-1.5">{l.most_contacted && <span className="text-[9px] uppercase tracking-[0.25em] border border-white px-2 py-0.5" data-testid={`directory-top-${l.listing_id}`}>Most contacted</span>}
      {l.plan !== 'listing' && <span className="text-[9px] uppercase tracking-[0.25em] bg-white text-black px-2 py-0.5" data-testid={`directory-featured-${l.listing_id}`}>Featured</span>}</span>
    </div>
    <h3 className="text-lg font-semibold mt-2">{l.name}</h3>
    <p className="text-sm text-zinc-300 mt-1">{l.tagline}</p>
    <p className="text-sm text-zinc-500 mt-3 whitespace-pre-wrap line-clamp-4">{l.description}</p>
    {!!l.serves?.length && <p className="text-xs text-zinc-500 mt-2" data-testid={`directory-serves-${l.listing_id}`}>Also serves: {l.serves.join(', ')}</p>}
    <div className="flex flex-wrap gap-x-4 gap-y-1 mt-4 text-xs text-zinc-300">
      <span className="flex items-center gap-1"><MapPin size={12} />{[l.city, l.country].filter(Boolean).join(', ')}</span>
      {l.website && <a href={l.website} target="_blank" rel="noopener noreferrer sponsored" onClick={() => track('website', [l.listing_id])} className="flex items-center gap-1 underline" data-testid={`directory-website-${l.listing_id}`}><Globe size={12} />Website</a>}
      <a href={`mailto:${l.email}`} onClick={() => track('email', [l.listing_id])} className="flex items-center gap-1 underline" data-testid={`directory-email-${l.listing_id}`}><Mail size={12} />{l.email}</a>
      {l.phone && <a data-testid={`directory-phone-${l.listing_id}`} href={`tel:${l.phone}`} onClick={() => track('phone', [l.listing_id])} className="flex items-center gap-1"><Phone size={12} />{l.phone}</a>}
    </div>
    <QuoteDialog l={l} />
  </article>
);

const BLANK = { name: '', category: '', tagline: '', description: '', website: '', email: '', phone: '', city: '', country: '', serves: [] };

export const AdvertiseForm = ({ plans, categories, plan, setPlan, user, login, other, max }) => {
  const [f, setF] = useState({ ...BLANK, category: categories[0] });
  const [busy, setBusy] = useState(false);
  const names = useCountryNames();
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const submit = async (e) => {
    e.preventDefault();
    if (!user) { login('/services/directory'); return; }
    setBusy(true);
    try { const d = await call('/directory/checkout', 'POST', { ...f, plan }); window.location.href = d.checkout_url; }
    catch (err) { toast.error(err.message); setBusy(false); }
  };
  return (
    <form onSubmit={submit} className="grid sm:grid-cols-2 gap-4 mt-6" data-testid="directory-form">
      <div className="sm:col-span-2 grid md:grid-cols-3 gap-3">
        {plans.map((p) => (
          <button key={p.plan_id} type="button" onClick={() => setPlan(p.plan_id)} data-testid={`directory-plan-${p.plan_id}`}
            className={`text-left p-5 border transition-colors ${plan === p.plan_id ? 'bg-white text-black border-white' : 'border-white/20 hover:border-white/60'}`}>
            <p className="font-semibold">{p.name}</p>
            <p className="font-mono text-2xl mt-2">${p.price_usd.toLocaleString('en-US')}<span className="text-xs opacity-60"> / {p.term_days} days</span></p>
            <ul className="mt-3 space-y-1 text-xs opacity-80">{p.perks.map((x) => <li key={x}>— {x}</li>)}</ul>
          </button>
        ))}
      </div>
      <Field label="Business name"><input required minLength={2} value={f.name} onChange={set('name')} className={inp} data-testid="directory-name" /></Field>
      <Field label="Category"><select value={f.category} onChange={set('category')} className={inp} data-testid="directory-category">{categories.map((c) => <option key={c}>{c}</option>)}</select></Field>
      <div className="sm:col-span-2"><Field label="Tagline"><input required minLength={5} maxLength={120} value={f.tagline} onChange={set('tagline')} placeholder="e.g. Cross-border M&A counsel for African markets" className={inp} data-testid="directory-tagline" /></Field></div>
      <div className="sm:col-span-2"><Field label="About your services"><textarea required minLength={20} maxLength={1200} rows={4} value={f.description} onChange={set('description')} className="w-full bg-black border border-white/20 p-3 text-sm" data-testid="directory-description" /></Field></div>
      <Field label="Public email"><input required type="email" value={f.email} onChange={set('email')} className={inp} data-testid="directory-email" /></Field>
      <Field label="Website (optional)"><input type="url" value={f.website} onChange={set('website')} placeholder="https://" className={inp} data-testid="directory-website" /></Field>
      <Field label="Phone (optional)"><input value={f.phone} onChange={set('phone')} className={inp} data-testid="directory-phone" /></Field>
      <Field label="City (optional)"><input value={f.city} onChange={set('city')} className={inp} data-testid="directory-city" /></Field>
      <Field label="Home country"><select required value={f.country} onChange={(e) => setF({ ...f, country: e.target.value, serves: f.serves.filter((x) => x !== e.target.value) })} className={inp} data-testid="directory-country"><option value="">Choose a country…</option>{names.map((n) => <option key={n}>{n}</option>)}<option value={other}>{other}</option></select></Field>
      <div className="sm:col-span-2"><Field label={`Other countries you serve (optional, up to ${max}) — your ad also appears on these country pages`}><ServesPicker names={names} value={f.serves} onChange={(serves) => setF({ ...f, serves })} max={max} exclude={f.country} testid="directory-serves" /></Field></div>
      <p className="sm:col-span-2 text-xs text-zinc-500">Every ad is reviewed before it goes live. If we can't approve it, your payment is refunded in full.</p>
      <button type="submit" disabled={busy} className="bg-white text-black h-12 px-8 text-[11px] uppercase tracking-[0.3em] font-semibold sm:w-fit flex items-center gap-2" data-testid="directory-submit">
        {busy && <Loader2 className="w-4 h-4 animate-spin" />}{user ? 'Continue to payment' : 'Sign in to advertise'}
      </button>
    </form>
  );
};

const STATUS = { pending_review: 'Paid · waiting for approval', live: 'Live', expired: 'Expired', rejected: 'Not approved · refunded' };

const MineCountries = ({ l, names, max, reload }) => {
  const [v, setV] = useState(l.serves || []);
  const save = () => call(`/directory/mine/${l.listing_id}/countries`, 'PUT', { serves: v }).then(() => { toast.success('Countries updated'); reload(); }).catch((e) => toast.error(e.message));
  return (
    <div className="w-full mt-2"><p className="text-[10px] uppercase tracking-[0.25em] text-zinc-500 mb-1">Countries served · {l.country}</p>
      <div className="flex flex-wrap gap-2 items-start"><div className="flex-1 min-w-[16rem]"><ServesPicker names={names} value={v} onChange={setV} max={max} exclude={l.country} testid={`directory-mine-serves-${l.listing_id}`} /></div>
        <button type="button" onClick={save} className="border border-white/40 px-4 h-11 text-[11px] uppercase tracking-[0.2em]" data-testid={`directory-mine-serves-save-${l.listing_id}`}>Save</button></div>
    </div>
  );
};

const Mentions = ({ l }) => (
  <div className="w-full mt-2" data-testid={`directory-mentions-${l.listing_id}`}>
    <p className="text-[10px] uppercase tracking-[0.25em] text-zinc-500 mb-1">Briefings that mentioned you · {l.mentions.length}</p>
    {l.mentions.length ? l.mentions.map((e) => (
      <div key={e.episode_id} className="flex flex-wrap items-center gap-3 py-1.5 border-t border-white/10" data-testid={`directory-mention-${e.episode_id}`}>
        <a href={`/episode/${e.episode_id}`} className="text-xs underline flex-1 min-w-[12rem]">{e.briefing_date} · {e.title}</a>
        <audio controls preload="none" src={`${API}/media/episodes/${e.episode_id}.mp3`} className="h-8" data-testid={`directory-mention-play-${e.episode_id}`} />
      </div>
    )) : <p className="text-xs text-zinc-500">Your sponsor mention airs in the 8:30am Market Open Briefing on weekdays; episodes appear here once they air.</p>}
  </div>
);

const LeadRouting = ({ l }) => {
  const [mode, setMode] = useState(l.lead_email ? 'private' : 'public');
  const [email, setEmail] = useState(l.lead_email || '');
  const save = () => call(`/directory/mine/${l.listing_id}/leads`, 'PUT', { lead_email: mode === 'private' ? email : null }).then(() => toast.success('Quote request delivery saved')).catch((e) => toast.error(e.message));
  return (
    <div className="w-full mt-2" data-testid={`directory-leadroute-${l.listing_id}`}>
      <p className="text-[10px] uppercase tracking-[0.25em] text-zinc-500 mb-1">Send quote requests to</p>
      <div className="flex flex-wrap gap-2 items-center">
        {[['public', `Public email (${l.email})`], ['private', 'A private inbox']].map(([k, t]) => (
          <button key={k} type="button" onClick={() => setMode(k)} className={`px-3 h-9 text-xs border ${mode === k ? 'bg-white text-black' : 'border-white/20'}`} data-testid={`directory-leadroute-${k}-${l.listing_id}`}>{t}</button>))}
        {mode === 'private' && <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="leads@yourfirm.com (never shown publicly)" className={`${inp} h-9 max-w-xs`} data-testid={`directory-leadroute-email-${l.listing_id}`} />}
        <button type="button" onClick={save} className="border border-white/40 px-4 h-9 text-[11px] uppercase tracking-[0.2em]" data-testid={`directory-leadroute-save-${l.listing_id}`}>Save</button>
      </div>
    </div>
  );
};

const UpgradeHint = ({ l }) => {
  const st = l.stats || {};
  const clicks = ['website', 'email', 'phone', 'lead'].reduce((a, k) => a + (st[k] || 0), 0);
  const go = () => call(`/directory/upgrade/${l.listing_id}`, 'POST').then((d) => { window.location.href = d.checkout_url; }).catch((e) => toast.error(e.message));
  return (
    <div className="w-full mt-2 border border-white p-4 flex flex-wrap gap-3 items-center justify-between" data-testid={`directory-upgrade-hint-${l.listing_id}`}>
      <p className="text-xs text-zinc-300 max-w-xl">{st.view} people saw your listing but only {clicks} got in touch. Featured listings sit above standard ones with a badge — upgrade for $499 and get 30 extra days on top of your remaining time.</p>
      <button type="button" onClick={go} className="bg-white text-black px-4 h-9 text-[11px] uppercase tracking-[0.2em] font-semibold" data-testid={`directory-upgrade-${l.listing_id}`}>Upgrade to Featured</button>
    </div>
  );
};

export const MyListings = () => {
  const [items, setItems] = useState([]);
  const [max, setMax] = useState(15);
  const names = useCountryNames();
  const load = useCallback(() => call('/directory/mine').then((d) => { setItems(d.items); setMax(d.max_serves); }).catch(() => {}), []);
  useEffect(() => { load(); }, [load]);
  const renew = (id) => call(`/directory/renew/${id}`, 'POST').then((d) => { window.location.href = d.checkout_url; }).catch((e) => toast.error(e.message));
  if (!items.length) return null;
  return (
    <section className="mt-16" data-testid="directory-mine">
      <h2 className="text-[11px] uppercase tracking-[0.35em] text-zinc-400">Your ads</h2>
      <div className="mt-4 space-y-2">{items.map((l) => (
        <div key={l.listing_id} className="border border-white/15 p-4 flex flex-wrap gap-3 items-center justify-between text-sm" data-testid={`directory-mine-${l.listing_id}`}>
          <span>{l.name} · {l.plan} · <span className="text-zinc-400" data-testid={`directory-mine-status-${l.listing_id}`}>{l.status === 'rejected' && !l.refunded ? 'Not approved' : STATUS[l.status] || l.status}</span>{l.live_until && l.status === 'live' ? ` until ${new Date(l.live_until).toLocaleDateString()}` : ''}
            {['live', 'expired'].includes(l.status) && <span className="block font-mono text-xs text-zinc-500 mt-1" data-testid={`directory-stats-${l.listing_id}`}>{[['view', 'view', 'views'], ['website', 'website click', 'website clicks'], ['email', 'email click', 'email clicks'], ['phone', 'call', 'calls'], ['lead', 'quote request', 'quote requests']].map(([k, one, many]) => `${l.stats?.[k] || 0} ${(l.stats?.[k] || 0) === 1 ? one : many}`).join(' · ')}</span>}</span>
          {l.upgrade_hint && <UpgradeHint l={l} />}
          {['live', 'expired', 'pending_review'].includes(l.status) && <LeadRouting l={l} />}
          {!!l.leads?.length && <div className="w-full mt-2" data-testid={`directory-leads-${l.listing_id}`}><p className="text-[10px] uppercase tracking-[0.25em] text-zinc-500 mb-1">Recent quote requests</p>
            {l.leads.map((x) => <div key={x.lead_id} className="border-t border-white/10 py-1.5 text-xs"><a href={`mailto:${x.email}`} className="underline">{x.name}{x.company ? ` · ${x.company}` : ''}</a> <span className="text-zinc-500">{new Date(x.created_at).toLocaleDateString()}</span><p className="text-zinc-400 whitespace-pre-wrap">{x.message}</p></div>)}</div>}
          {l.plan === 'premier' && ['live', 'expired'].includes(l.status) && <Mentions l={l} />}
          {['live', 'expired', 'pending_review'].includes(l.status) && <MineCountries l={l} names={names} max={max} reload={load} />}
          {['live', 'expired'].includes(l.status) && <button type="button" onClick={() => renew(l.listing_id)} className="border border-white px-4 h-9 text-[11px] uppercase tracking-[0.2em]" data-testid={`directory-renew-${l.listing_id}`}>Renew 30 days</button>}
        </div>))}
      </div>
    </section>
  );
};

export const DirectoryAdmin = ({ reload }) => {
  const [d, setD] = useState(null);
  const load = useCallback(() => call('/directory/admin').then(setD).catch(() => {}), []);
  useEffect(() => { load(); }, [load]);
  const review = (id, decision) => call(`/directory/admin/${id}`, 'POST', { decision }).then((r) => { toast.success(r.status === 'live' ? 'Approved — now live' : r.refunded ? 'Rejected and refunded' : 'Rejected'); load(); reload(); }).catch((e) => toast.error(e.message));
  if (!d) return null;
  return (
    <section className="mt-16 border border-white/30 p-6" data-testid="directory-admin">
      <h2 className="text-lg font-bold">Admin · Advertising</h2>
      <p className="text-xs text-zinc-400 mt-1" data-testid="directory-admin-revenue">Revenue ${d.revenue.toLocaleString('en-US')} · {d.pending} waiting for review</p>
      <div className="mt-4 space-y-2">{d.items.map((l) => (
        <div key={l.listing_id} className="border border-white/10 p-3 text-xs flex flex-wrap gap-3 items-start" data-testid={`directory-admin-${l.listing_id}`}>
          <div className="flex-1 min-w-0"><p className="text-white">{l.name} · {l.category} · {l.plan} · <b>{l.status}</b> · {l.owner_email}</p><p className="text-zinc-400 mt-1">{l.tagline}</p><p className="text-zinc-500 mt-1 whitespace-pre-wrap">{l.description}</p></div>
          {l.status === 'pending_review' && <div className="flex gap-2">
            <button type="button" onClick={() => review(l.listing_id, 'approve')} className="bg-white text-black px-3 h-8 uppercase tracking-[0.15em]" data-testid={`directory-approve-${l.listing_id}`}>Approve</button>
            <button type="button" onClick={() => review(l.listing_id, 'reject')} className="border border-white/40 px-3 h-8 uppercase tracking-[0.15em]" data-testid={`directory-reject-${l.listing_id}`}>Reject & refund</button>
          </div>}
        </div>))}
        {!d.items.length && <p className="text-zinc-500 text-xs">No ads yet.</p>}
      </div>
    </section>
  );
};
