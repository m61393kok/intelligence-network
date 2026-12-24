import React, { useEffect, useMemo, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { toast } from 'sonner';
import { ArrowRight, Check } from 'lucide-react';
import { call } from '../components/gm/common';
import { Shell, inp, Field } from '../components/svc/Shell';

const QuoteForm = ({ item }) => {
  const [f, setF] = useState({ name: '', email: '', company: '', phone: '', message: '', website: '' });
  const [busy, setBusy] = useState(false);
  const [sent, setSent] = useState(false);
  useEffect(() => { setSent(false); }, [item.id]);
  const submit = (e) => {
    e.preventDefault();
    setBusy(true);
    call('/catalog/enquiry', 'POST', { ...f, service_id: item.id }).then(() => { setSent(true); toast.success('Request sent — we will reply by email'); }).catch((err) => toast.error(err.message)).finally(() => setBusy(false));
  };
  if (sent) return <p className="flex items-center gap-2 text-white" data-testid="catalog-quote-sent"><Check className="w-4 h-4" />Thanks — your request for {item.name} is in. We'll reply by email.</p>;
  return (
    <form onSubmit={submit} className="grid sm:grid-cols-2 gap-4" data-testid="catalog-quote-form">
      <Field label="Your name"><input required minLength={2} value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} className={inp} data-testid="catalog-quote-name" /></Field>
      <Field label="Email"><input required type="email" value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} className={inp} data-testid="catalog-quote-email" /></Field>
      <Field label="Organisation (optional)"><input value={f.company} onChange={(e) => setF({ ...f, company: e.target.value })} className={inp} data-testid="catalog-quote-company" /></Field>
      <Field label="Phone (optional)"><input value={f.phone} onChange={(e) => setF({ ...f, phone: e.target.value })} className={inp} data-testid="catalog-quote-phone" /></Field>
      <div className="sm:col-span-2"><Field label="What do you need?"><textarea required minLength={10} rows={4} value={f.message} onChange={(e) => setF({ ...f, message: e.target.value })} className={`${inp} h-auto py-2`} data-testid="catalog-quote-message" /></Field></div>
      <input type="text" tabIndex={-1} autoComplete="off" value={f.website} onChange={(e) => setF({ ...f, website: e.target.value })} className="hidden" aria-hidden="true" />
      <button type="submit" disabled={busy} className="sm:col-span-2 bg-white text-black h-12 text-[11px] uppercase tracking-[0.3em] font-semibold disabled:opacity-50" data-testid="catalog-quote-submit">{busy ? 'Sending…' : 'Request a quote'}</button>
    </form>
  );
};

export default function ServiceCatalog() {
  const [d, setD] = useState(null);
  const [params, setParams] = useSearchParams();
  const nav = useNavigate();
  useEffect(() => { call('/catalog').then(setD).catch((e) => toast.error(e.message)); }, []);
  const picked = useMemo(() => d?.items.find((i) => i.id === params.get('service')), [d, params]);
  const pick = (id) => { setParams({ service: id }, { replace: true }); setTimeout(() => document.getElementById('catalog-selected')?.scrollIntoView({ behavior: 'smooth' }), 50); };
  return (
    <Shell testid="catalog-page">
      <p className="text-[10px] uppercase tracking-[0.4em] text-zinc-500">Services & pricing</p>
      <h1 className="text-4xl sm:text-5xl lg:text-6xl font-bold tracking-tight mt-4 max-w-3xl">Choose the one service you need.</h1>
      <p className="text-zinc-400 mt-5 max-w-2xl">Everything Wall Street Terminal offers businesses, governments, investors and students. Priced services can be bought online; for the rest, request a quote for exactly that service.</p>
      {!d && <p className="text-zinc-500 mt-12">Loading…</p>}
      {d && (
        <div className="grid lg:grid-cols-[1fr_24rem] gap-10 mt-14 items-start">
          <div className="space-y-12">
            {d.groups.map((g) => (
              <section key={g} data-testid={`catalog-group-${g.split(' ')[0].toLowerCase()}`}>
                <h2 className="text-[11px] uppercase tracking-[0.3em] text-zinc-400 border-b border-white/15 pb-3">{g}</h2>
                <div role="radiogroup" className="divide-y divide-white/10">
                  {d.items.filter((i) => i.group === g).map((i) => (
                    <button key={i.id} type="button" role="radio" aria-checked={picked?.id === i.id} onClick={() => pick(i.id)}
                      className={`w-full text-left py-4 px-3 flex gap-4 items-start transition-colors ${picked?.id === i.id ? 'bg-white text-black' : 'hover:bg-white/5'}`} data-testid={`catalog-item-${i.id}`}>
                      <span className={`mt-1 w-4 h-4 shrink-0 rounded-full border ${picked?.id === i.id ? 'border-black bg-black' : 'border-white/40'}`} />
                      <span className="flex-1 min-w-0">
                        <span className="block text-sm font-semibold">{i.name}</span>
                        <span className={`block text-xs mt-1 ${picked?.id === i.id ? 'text-zinc-700' : 'text-zinc-500'}`}>{i.summary}</span>
                      </span>
                      <span className="text-xs font-mono shrink-0 text-right max-w-[11rem]" data-testid={`catalog-price-${i.id}`}>{i.price || 'Quote'}</span>
                    </button>
                  ))}
                </div>
              </section>
            ))}
          </div>
          <aside id="catalog-selected" className="lg:sticky lg:top-6 border border-white/20 p-6" data-testid="catalog-selected">
            {!picked && <p className="text-zinc-400 text-sm" data-testid="catalog-none">Select a service on the left to see how to buy it or request a quote.</p>}
            {picked && (
              <div className="space-y-5">
                <p className="text-[10px] uppercase tracking-[0.3em] text-zinc-500">{picked.group}</p>
                <p className="text-2xl font-semibold" data-testid="catalog-selected-name">{picked.name}</p>
                <p className="text-sm text-zinc-400">{picked.summary}</p>
                <p className="font-mono text-lg" data-testid="catalog-selected-price">{picked.price || 'Priced on request'}</p>
                {picked.action === 'buy'
                  ? <button type="button" onClick={() => nav(picked.href)} className="w-full bg-white text-black h-12 text-[11px] uppercase tracking-[0.3em] font-semibold flex items-center justify-center gap-2" data-testid="catalog-buy">Buy now <ArrowRight className="w-4 h-4" /></button>
                  : <QuoteForm item={picked} />}
              </div>
            )}
          </aside>
        </div>
      )}
    </Shell>
  );
}
