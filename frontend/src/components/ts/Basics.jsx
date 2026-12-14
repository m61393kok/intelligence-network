import React, { useState } from 'react';
import { toast } from 'sonner';
import { call, Status, major } from '../gm/common';

const inp = 'bg-black border border-white/20 h-10 px-3 text-sm outline-none focus:border-white w-full';
export const ZERO_DEC = ['JPY', 'XOF', 'XAF', 'KRW', 'GNF', 'RWF', 'UGX', 'VND', 'KMF', 'DJF', 'XPF', 'VUV', 'BIF', 'ISK', 'PYG', 'CLP'];
export const Field = ({ label, children }) => <label className="block"><span className="block text-[10px] uppercase tracking-[0.25em] text-zinc-500 mb-1">{label}</span>{children}</label>;
export const Input = (p) => <input {...p} className={inp} />;
export const Select = ({ options, ...p }) => <select {...p} className={inp}>{options.map((o) => <option key={o} value={o}>{o}</option>)}</select>;
export const Btn = ({ children, ...p }) => <button {...p} className="bg-white text-black px-5 h-10 text-[11px] uppercase tracking-[0.2em] font-semibold hover:bg-zinc-200 disabled:opacity-40 transition-colors">{children}</button>;

export const Onboarding = ({ meta, reload }) => {
  const [f, setF] = useState({ legal_name: '', registration_number: '', jurisdiction: 'NG', customer_type: 'business', address: '', owner: '', pct: '' });
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  if (meta.org) {
    const o = meta.org;
    return (
      <div className="border border-white/15 p-5 space-y-2" data-testid="ts-org-status">
        <p className="font-semibold">{o.legal_name} <span className="font-mono text-xs text-zinc-500">· {o.jurisdiction} · {o.customer_type.replace('_', ' ')}</span></p>
        <p className="text-sm">KYB: <Status s={o.kyb_status === 'approved' ? 'Live' : o.kyb_status === 'rejected' ? 'Unavailable' : 'Partner Onboarding'} testid="ts-kyb-status" /> <span className="text-zinc-400 ml-2">{o.kyb_status.replace('_', ' ')}</span></p>
        <p className="text-xs text-zinc-500">Sanctions: {o.screening.sanctions} · PEP: {o.screening.pep} · Jurisdiction verified: {String(o.jurisdiction_verified)} · Provider-approved entity: {String(o.provider_entity_approved)}</p>
        {o.kyb_status !== 'approved' && <p className="text-xs text-zinc-400">The compliance team reviews your KYB. Payments unlock once approved.</p>}
      </div>
    );
  }
  const submit = async () => {
    try {
      await call('/ts/org', 'POST', { legal_name: f.legal_name, registration_number: f.registration_number, jurisdiction: f.jurisdiction, customer_type: f.customer_type,
        address: f.address, beneficial_owners: f.owner ? [{ name: f.owner, ownership_pct: Number(f.pct) || null }] : [] });
      toast.success('Submitted for KYB review'); reload();
    } catch (e) { toast.error(e.message); }
  };
  return (
    <div className="grid md:grid-cols-2 gap-4 max-w-3xl" data-testid="ts-org-form">
      <Field label="Legal entity name"><Input value={f.legal_name} onChange={set('legal_name')} data-testid="ts-org-name" /></Field>
      <Field label="Registration number"><Input value={f.registration_number} onChange={set('registration_number')} data-testid="ts-org-reg" /></Field>
      <Field label="Jurisdiction of incorporation"><Select value={f.jurisdiction} onChange={set('jurisdiction')} options={[...meta.africa, 'US']} data-testid="ts-org-jurisdiction" /></Field>
      <Field label="Customer type"><Select value={f.customer_type} onChange={set('customer_type')} options={meta.customer_types} data-testid="ts-org-type" /></Field>
      <div className="md:col-span-2"><Field label="Registered address"><Input value={f.address} onChange={set('address')} data-testid="ts-org-address" /></Field></div>
      <Field label="Beneficial owner (25%+)"><Input value={f.owner} onChange={set('owner')} data-testid="ts-org-owner" /></Field>
      <Field label="Ownership %"><Input type="number" value={f.pct} onChange={set('pct')} data-testid="ts-org-pct" /></Field>
      <div><Btn onClick={submit} data-testid="ts-org-submit">Submit for KYB</Btn></div>
    </div>
  );
};

export const RouteCheck = ({ meta }) => {
  const [f, setF] = useState({ origin: meta.org?.jurisdiction || 'NG', destination: 'US', customer_type: meta.org?.customer_type || 'business', funding_currency: 'USD', payout_currency: 'USD', purpose: 'goods_import', amount: '5000', funding_method: 'bank_transfer' });
  const [res, setRes] = useState(null);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const check = async () => {
    const units = ZERO_DEC.includes(f.funding_currency.toUpperCase()) ? 0 : 2;
    try { setRes(await call('/ts/eligibility', 'POST', { ...f, funding_currency: f.funding_currency.toUpperCase(), payout_currency: f.payout_currency.toUpperCase(), amount_minor: Math.round(Number(f.amount) * 10 ** units) })); } catch (e) { toast.error(e.message); }
  };
  return (
    <div className="space-y-4" data-testid="ts-route-check">
      <p className="text-sm text-zinc-400">Check support before you collect beneficiary details or invoices.</p>
      <div className="grid sm:grid-cols-4 gap-3">
        <Field label="From"><Select value={f.origin} onChange={set('origin')} options={[...meta.africa, 'US']} data-testid="ts-check-origin" /></Field>
        <Field label="To"><Select value={f.destination} onChange={set('destination')} options={meta.destinations} data-testid="ts-check-destination" /></Field>
        <Field label="Customer type"><Select value={f.customer_type} onChange={set('customer_type')} options={meta.customer_types} /></Field>
        <Field label="Purpose"><Select value={f.purpose} onChange={set('purpose')} options={meta.purposes} data-testid="ts-check-purpose" /></Field>
        <Field label="Funding currency"><Input value={f.funding_currency} onChange={set('funding_currency')} maxLength={3} data-testid="ts-check-funding" /></Field>
        <Field label="Payout currency"><Input value={f.payout_currency} onChange={set('payout_currency')} maxLength={3} data-testid="ts-check-payout" /></Field>
        <Field label="Amount"><Input type="number" value={f.amount} onChange={set('amount')} data-testid="ts-check-amount" /></Field>
        <Field label="Funding method"><Select value={f.funding_method} onChange={set('funding_method')} options={['bank_transfer', 'partner_balance', 'card']} /></Field>
      </div>
      <Btn onClick={check} data-testid="ts-check-btn">Check routes</Btn>
      {res && (
        <div data-testid="ts-check-result">
          <p className="font-semibold mb-2">{res.supported ? 'Supported — at least one eligible route.' : 'Not supported by any active route.'}</p>
          {res.routes.map((r) => (
            <div key={r.route_id} className="flex flex-wrap items-center gap-3 py-2 border-b border-white/5 text-sm" data-testid={`ts-route-${r.route_id}`}>
              <span className={r.eligible ? 'text-white font-semibold' : 'text-zinc-500'}>{r.eligible ? '✓' : '×'} {r.method.replace('_', ' ')}</span>
              <Status s={r.status} /><span className="text-xs text-zinc-500">{r.provider}</span>
              {!r.eligible && <span className="text-xs text-zinc-500 w-full">{r.reasons.join(' · ')}</span>}
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

export const QuoteCard = ({ q, units, onAccept, onRefresh, busy }) => {
  const expired = new Date(q.expires_at) < new Date();
  return (
    <div className="border border-white/20 p-5 space-y-2" data-testid="ts-quote">
      <div className="flex flex-wrap justify-between gap-2"><p className="font-semibold">Executable quote · {q.provider}</p><span className="font-mono text-xs" data-testid="ts-quote-expiry">{expired ? 'EXPIRED' : `expires ${new Date(q.expires_at).toLocaleTimeString()}`}</span></div>
      <div className="grid sm:grid-cols-2 gap-x-8 gap-y-1 font-mono text-sm">
        <span className="text-zinc-500">Rate</span><span data-testid="ts-quote-rate">1 {q.funding_currency} = {q.rate} {q.target_currency}</span>
        <span className="text-zinc-500">Spread</span><span>{(q.spread_bps / 100).toFixed(2)}%</span>
        {q.fees.map((f) => [<span key={f.label} className="text-zinc-500">{f.label}</span>, <span key={`${f.label}v`}>{major(f.amount_minor, q.funding_currency, units[q.funding_currency])}</span>])}
        <span className="text-zinc-500">Total debit</span><span data-testid="ts-quote-total">{major(q.total_debit_minor, q.funding_currency, units[q.funding_currency])}</span>
        <span className="text-zinc-500">Recipient gets</span><span data-testid="ts-quote-target">{major(q.target_amount_minor, q.target_currency, units[q.target_currency])}</span>
        <span className="text-zinc-500">Expected delivery</span><span>{q.expected_delivery}</span>
      </div>
      <p className="text-[10px] font-mono text-zinc-500">Market reference {q.indicative_reference.rate} — <Status s="Indicative" /> {q.indicative_reference.source}, {q.indicative_reference.as_of}. Not used for execution.</p>
      {expired ? <Btn onClick={onRefresh} data-testid="ts-quote-refresh">Refresh quote</Btn> : <Btn onClick={onAccept} disabled={busy} data-testid="ts-quote-accept">Approve & submit</Btn>}
    </div>
  );
};
