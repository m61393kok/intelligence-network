import React, { useCallback, useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { toast } from 'sonner';
import { Bot, Workflow, FileText, PhoneCall, BarChart3, Cpu, Loader2 } from 'lucide-react';
import { useAuth } from '../App';
import { call } from '../components/gm/common';
import { Shell, Field, inp, StatusSelect } from '../components/svc/Shell';
import { CaseStudies } from '../components/svc/Extras';

const ICONS = [Bot, Workflow, FileText, PhoneCall, BarChart3, Cpu];
const EMPTY = { name: '', organisation: '', org_type: 'business', email: '', phone: '', services: [], budget: '', message: '', website: '' };

const Packages = ({ packages, user, login }) => {
  const [org, setOrg] = useState('');
  const [busy, setBusy] = useState('');
  const buy = async (p) => {
    if (!user) { sessionStorage.setItem('post_login_redirect', '/services/ai-agency'); login(); return; }
    if (org.trim().length < 2) { toast.error('Add your organisation name first'); return; }
    setBusy(p.package_id);
    try { const d = await call('/agency/checkout', 'POST', { package_id: p.package_id, organisation: org, origin_url: window.location.origin }); window.location.href = d.checkout_url; }
    catch (e) { toast.error(e.message); setBusy(''); }
  };
  return (
    <section className="mt-16" data-testid="agency-packages">
      <h2 className="text-[11px] uppercase tracking-[0.35em] text-zinc-400">Fixed packages</h2>
      {packages.some((p) => p.price_usd) && <input value={org} onChange={(e) => setOrg(e.target.value)} placeholder="Organisation name (for the invoice)" className={`${inp} max-w-md mt-4`} data-testid="agency-package-org" />}
      <div className="grid md:grid-cols-3 gap-4 mt-4">
        {packages.map((p) => (
          <div key={p.package_id} className="border border-white/15 p-6 flex flex-col" data-testid={`agency-package-${p.package_id}`}>
            <h3 className="text-lg font-semibold">{p.name}</h3>
            <p className="text-sm text-zinc-400 mt-2 flex-1">{p.summary}</p>
            <p className="font-mono text-2xl mt-4" data-testid={`agency-package-price-${p.package_id}`}>{p.price_usd ? `$${p.price_usd.toLocaleString('en-US')}` : 'Pricing on request'}</p>
            <button type="button" disabled={!!busy} onClick={() => (p.price_usd ? buy(p) : document.querySelector('[data-testid="agency-enquiry"]')?.scrollIntoView({ behavior: 'smooth' }))} data-testid={`agency-package-buy-${p.package_id}`}
              className="mt-4 bg-white text-black h-11 text-[11px] uppercase tracking-[0.25em] font-semibold disabled:opacity-30 flex items-center justify-center gap-2">
              {busy === p.package_id && <Loader2 className="w-4 h-4 animate-spin" />}{p.price_usd ? 'Buy package' : 'Enquire below'}
            </button>
          </div>
        ))}
      </div>
    </section>
  );
};

const Admin = ({ packages, reload }) => {
  const [pk, setPk] = useState(packages);
  const [d, setD] = useState(null);
  const load = useCallback(() => call('/agency/admin').then(setD).catch(() => {}), []);
  useEffect(() => { load(); }, [load]);
  const save = () => call('/agency/admin/packages', 'PUT', { packages: pk.map((p) => ({ ...p, price_usd: p.price_usd ? Number(p.price_usd) : null })) }).then(() => { toast.success('Packages saved'); reload(); }).catch((e) => toast.error(e.message));
  return (
    <section className="mt-16 border border-white/30 p-6 space-y-6" data-testid="agency-admin">
      <h2 className="text-lg font-bold">Admin</h2>
      <div className="space-y-2">
        {pk.map((p, i) => (
          <div key={p.package_id} className="grid md:grid-cols-[12rem_1fr_9rem] gap-2">
            <input value={p.name} onChange={(e) => setPk(pk.map((x, j) => (j === i ? { ...x, name: e.target.value } : x)))} className={inp} data-testid={`agency-admin-name-${p.package_id}`} />
            <input value={p.summary} onChange={(e) => setPk(pk.map((x, j) => (j === i ? { ...x, summary: e.target.value } : x)))} className={inp} />
            <input type="number" min="1" value={p.price_usd || ''} placeholder="Price $" onChange={(e) => setPk(pk.map((x, j) => (j === i ? { ...x, price_usd: e.target.value } : x)))} className={`${inp} font-mono`} data-testid={`agency-admin-price-${p.package_id}`} />
          </div>
        ))}
        <button type="button" onClick={save} className="bg-white text-black px-5 h-10 text-[11px] uppercase tracking-[0.2em] font-semibold" data-testid="agency-admin-save">Save packages</button>
      </div>
      <div className="text-xs space-y-2" data-testid="agency-admin-enquiries">
        <p className="text-[10px] uppercase tracking-[0.3em] text-zinc-500">Enquiries & paid orders</p>
        {(d?.orders || []).map((o) => <p key={o.order_id} className="text-white">PAID · {o.package} · {o.organisation} · ${o.amount} · {o.email}</p>)}
        {(d?.enquiries || []).map((q) => (
          <div key={q.enquiry_id} className="border border-white/10 p-3 flex flex-wrap gap-3 items-start" data-testid={`agency-enquiry-${q.enquiry_id}`}>
            <div className="flex-1 min-w-0"><p className="text-white">{q.organisation} ({q.org_type}) · {q.name} · <a href={`mailto:${q.email}`} className="underline">{q.email}</a> {q.phone}</p>
              <p className="text-zinc-400">{q.services.join(', ')}{q.budget ? ` · budget ${q.budget}` : ''}</p><p className="text-zinc-300 mt-1 whitespace-pre-wrap">{q.message}</p></div>
            <StatusSelect value={q.status} onChange={(s) => call(`/agency/admin/enquiries/${q.enquiry_id}`, 'POST', { status: s }).then(load)} testid={`agency-enquiry-status-${q.enquiry_id}`} />
          </div>
        ))}
        {d && !d.enquiries.length && !d.orders.length && <p className="text-zinc-500">No enquiries yet.</p>}
      </div>
    </section>
  );
};

export default function AiAgency() {
  const { user, login } = useAuth();
  const [info, setInfo] = useState(null);
  const [f, setF] = useState(EMPTY);
  const [sent, setSent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [params, setParams] = useSearchParams();
  const load = useCallback(() => call('/agency').then(setInfo), []);
  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    const sid = params.get('order_session');
    if (!sid) return;
    call(`/agency/orders/status/${sid}`).then((d) => { toast[d.status === 'paid' ? 'success' : 'message'](d.status === 'paid' ? 'Payment received — our team will contact you within one business day' : 'Payment processing'); setParams({}, { replace: true }); }).catch(() => {});
  }, [params, setParams]);
  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    try { await call('/agency/enquiry', 'POST', f); setSent(true); setF(EMPTY); } catch (err) { toast.error(err.message); } finally { setBusy(false); }
  };
  return (
    <Shell testid="agency-page">
      <p className="text-[10px] uppercase tracking-[0.4em] text-zinc-500">Services · For businesses & government agencies</p>
      <h1 className="text-4xl sm:text-5xl lg:text-6xl font-bold tracking-tight mt-4 max-w-4xl">AI Automation Agency</h1>
      <p className="text-zinc-400 mt-6 max-w-2xl" data-testid="agency-delivers">{info?.delivers}</p>
      <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-px bg-white/10 mt-12 border border-white/10">
        {(info?.services || []).map((s, i) => { const I = ICONS[i] || Cpu; return <div key={s} className="bg-black p-6" data-testid={`agency-service-${i}`}><I size={20} /><p className="mt-4 font-semibold">{s}</p></div>; })}
      </div>
      {info && <Packages packages={info.packages} user={user} login={login} />}
      <CaseStudies isAdmin={!!user?.is_admin} />
      <section className="mt-16 max-w-3xl" data-testid="agency-enquiry">
        <h2 className="text-[11px] uppercase tracking-[0.35em] text-zinc-400">Tell us what you want to automate</h2>
        {sent ? <p className="mt-6 border border-white p-6" data-testid="agency-enquiry-sent">Thank you — your enquiry is in. We reply with a proposal within two business days.</p> : (
          <form onSubmit={submit} className="grid sm:grid-cols-2 gap-4 mt-6">
            <Field label="Your name"><input required value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} className={inp} data-testid="agency-name" /></Field>
            <Field label="Organisation"><input required value={f.organisation} onChange={(e) => setF({ ...f, organisation: e.target.value })} className={inp} data-testid="agency-org" /></Field>
            <Field label="Type"><div className="flex gap-2">{['business', 'government'].map((t) => <button key={t} type="button" onClick={() => setF({ ...f, org_type: t })} data-testid={`agency-type-${t}`} className={`flex-1 h-11 border text-sm capitalize ${f.org_type === t ? 'bg-white text-black' : 'border-white/20'}`}>{t === 'government' ? 'Government agency' : 'Business'}</button>)}</div></Field>
            <Field label="Budget (optional)"><input value={f.budget} onChange={(e) => setF({ ...f, budget: e.target.value })} placeholder="e.g. $25k–$50k" className={inp} data-testid="agency-budget" /></Field>
            <Field label="Email"><input required type="email" value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} className={inp} data-testid="agency-email" /></Field>
            <Field label="Phone (optional)"><input value={f.phone} onChange={(e) => setF({ ...f, phone: e.target.value })} className={inp} data-testid="agency-phone" /></Field>
            <div className="sm:col-span-2"><Field label="Services of interest"><div className="flex flex-wrap gap-2">{(info?.services || []).map((s) => (
              <button key={s} type="button" onClick={() => setF({ ...f, services: f.services.includes(s) ? f.services.filter((x) => x !== s) : [...f.services, s] })} data-testid={`agency-pick-${s.split(' ')[0].toLowerCase()}`}
                className={`px-3 py-1.5 text-xs border ${f.services.includes(s) ? 'bg-white text-black' : 'border-white/20 text-zinc-300'}`}>{s}</button>))}</div></Field></div>
            <div className="sm:col-span-2"><Field label="What should we automate?"><textarea required minLength={20} rows={5} value={f.message} onChange={(e) => setF({ ...f, message: e.target.value })} className="w-full bg-black border border-white/20 p-3 text-sm" data-testid="agency-message" /></Field></div>
            <input type="text" tabIndex={-1} autoComplete="off" value={f.website} onChange={(e) => setF({ ...f, website: e.target.value })} className="hidden" aria-hidden="true" />
            <button type="submit" disabled={busy} className="bg-white text-black h-12 px-8 text-[11px] uppercase tracking-[0.3em] font-semibold sm:w-fit flex items-center gap-2" data-testid="agency-submit">{busy && <Loader2 className="w-4 h-4 animate-spin" />}Send enquiry</button>
          </form>
        )}
      </section>
      {user?.is_admin && info && <Admin packages={info.packages} reload={load} />}
    </Shell>
  );
}
