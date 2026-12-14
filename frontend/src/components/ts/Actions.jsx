import React, { useEffect, useState } from 'react';
import { toast } from 'sonner';
import { call, Status, major } from '../gm/common';
import { Field, Input, Select, Btn, QuoteCard } from './Basics';

const UNITS = new Proxy({ JPY: 0, XOF: 0, XAF: 0, KRW: 0, GNF: 0, RWF: 0 }, { get: (t, k) => (k in t ? t[k] : 2) });
const toMinor = (v, ccy) => Math.round(Number(v) * 10 ** UNITS[ccy]);
const newKey = () => `idem-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;

export const BuyFx = ({ meta, onDone }) => {
  const [f, setF] = useState({ funding_currency: 'USD', target_currency: 'EUR', amount: '1000', purpose: 'treasury_conversion', route_id: 'sbx-fx' });
  const [q, setQ] = useState(null);
  const [busy, setBusy] = useState(false);
  const [key, setKey] = useState(newKey());
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const quote = async () => {
    try { setQ(await call('/ts/quotes', 'POST', { ...f, amount_minor: toMinor(f.amount, f.funding_currency), delivery: 'balance' })); setKey(newKey()); } catch (e) { toast.error(e.message); }
  };
  const accept = async () => {
    setBusy(true);
    try {
      const p = await call(`/ts/quotes/${q.quote_id}/accept`, 'POST', { idempotency_key: key });
      if (p.status === 'awaiting_card_funding') {
        const s = await call(`/ts/payments/${p.payment_id}/card-checkout`, 'POST');
        window.location.href = s.checkout_url; return;
      }
      toast.success(`Submitted · ${p.status.replace('_', ' ')}`); setQ(null); onDone();
    } catch (e) { toast.error(e.message); } finally { setBusy(false); }
  };
  return (
    <div className="space-y-4 max-w-3xl" data-testid="ts-buy-fx">
      <div className="grid sm:grid-cols-5 gap-3">
        <Field label="Fund with"><Input value={f.funding_currency} onChange={set('funding_currency')} maxLength={3} data-testid="ts-fx-funding" /></Field>
        <Field label="Buy"><Input value={f.target_currency} onChange={set('target_currency')} maxLength={3} data-testid="ts-fx-target" /></Field>
        <Field label="Amount"><Input type="number" value={f.amount} onChange={set('amount')} data-testid="ts-fx-amount" /></Field>
        <Field label="Purpose"><Select value={f.purpose} onChange={set('purpose')} options={meta.purposes} data-testid="ts-fx-purpose" /></Field>
        <Field label="Funding method"><Select value={f.route_id} onChange={set('route_id')} options={['sbx-fx', 'stripe-card']} data-testid="ts-fx-route" /></Field>
      </div>
      <p className="text-xs text-zinc-500">sbx-fx: convert into a partner-held balance (simulated) · stripe-card: fund with an existing card via Stripe test mode (hosted card form + 3-D Secure). Card funding is a separate method from card payouts.</p>
      <Btn onClick={quote} data-testid="ts-fx-quote-btn">Get quote</Btn>
      {q && <QuoteCard q={q} units={UNITS} busy={busy} onAccept={accept} onRefresh={quote} />}
    </div>
  );
};

export const PaySupplier = ({ meta, onDone }) => {
  const [bens, setBens] = useState([]);
  const [b, setB] = useState({ name: '', country: 'CN', currency: 'CNY', bank_name: '', account_number: '', swift_bic: '', address: '' });
  const [inv, setInv] = useState(null);
  const [f, setF] = useState({ funding_currency: 'USD', amount: '2500', purpose: 'goods_import', beneficiary_id: '' });
  const [q, setQ] = useState(null);
  const [key, setKey] = useState(newKey());
  const [busy, setBusy] = useState(false);
  const load = () => call('/ts/beneficiaries').then((d) => setBens(d.beneficiaries)).catch(() => {});
  useEffect(() => { load(); }, []);
  const setb = (k) => (e) => setB({ ...b, [k]: e.target.value });
  const addBen = async () => { try { const r = await call('/ts/beneficiaries', 'POST', { ...b, swift_bic: b.swift_bic || null }); toast.success(`Beneficiary ${r.verification}`); load(); } catch (e) { toast.error(e.message); } };
  const upload = async (e) => {
    const fd = new FormData(); fd.append('file', e.target.files[0]); fd.append('reference', 'supplier invoice');
    try { setInv(await call('/ts/invoices', 'POST', fd, true)); toast.success('Invoice encrypted and stored'); } catch (err) { toast.error(err.message); }
  };
  const ben = bens.find((x) => x.beneficiary_id === f.beneficiary_id);
  const quote = async () => {
    if (!ben) { toast.error('Pick a beneficiary'); return; }
    try {
      setQ(await call('/ts/quotes', 'POST', { funding_currency: f.funding_currency, target_currency: ben.currency, amount_minor: toMinor(f.amount, f.funding_currency),
        purpose: f.purpose, route_id: 'sbx-bank', destination: ben.country, delivery: 'payout' }));
      setKey(newKey());
    } catch (e) { toast.error(e.message); }
  };
  const accept = async () => {
    setBusy(true);
    try { const p = await call(`/ts/quotes/${q.quote_id}/accept`, 'POST', { idempotency_key: key, beneficiary_id: ben.beneficiary_id, invoice_id: inv?.invoice_id }); toast.success(`Payment ${p.status.replace('_', ' ')}`); setQ(null); onDone(); } catch (e) { toast.error(e.message); } finally { setBusy(false); }
  };
  return (
    <div className="space-y-6 max-w-4xl" data-testid="ts-pay-supplier">
      <div className="border border-white/10 p-4 space-y-3">
        <p className="text-[11px] uppercase tracking-[0.25em] text-zinc-400">1 · Beneficiary</p>
        <div className="grid sm:grid-cols-4 gap-3">
          {[['name', 'Supplier name'], ['country', 'Country (ISO2)'], ['currency', 'Currency'], ['bank_name', 'Bank'], ['account_number', 'Account / IBAN'], ['swift_bic', 'SWIFT/BIC'], ['address', 'Address']].map(([k, l]) => (
            <Field key={k} label={l}><Input value={b[k]} onChange={setb(k)} data-testid={`ts-ben-${k}`} /></Field>
          ))}
          <div className="self-end"><Btn onClick={addBen} data-testid="ts-ben-add">Add & verify</Btn></div>
        </div>
        <Select value={f.beneficiary_id} onChange={(e) => setF({ ...f, beneficiary_id: e.target.value })} options={['', ...bens.map((x) => x.beneficiary_id)]} data-testid="ts-ben-select" />
        {bens.map((x) => <p key={x.beneficiary_id} className="text-xs font-mono text-zinc-500">{x.beneficiary_id.slice(0, 8)} · {x.name} · {x.country} {x.currency} · {x.account_masked} · {x.verification}</p>)}
      </div>
      <div className="border border-white/10 p-4 space-y-3">
        <p className="text-[11px] uppercase tracking-[0.25em] text-zinc-400">2 · Invoice & purpose</p>
        <input type="file" accept="application/pdf,image/png,image/jpeg" onChange={upload} data-testid="ts-invoice-input" className="text-sm" />
        {inv && <p className="text-xs font-mono text-zinc-400" data-testid="ts-invoice-ok">{inv.filename} · sha256 {inv.sha256.slice(0, 12)}…</p>}
        <div className="grid sm:grid-cols-3 gap-3">
          <Field label="Pay from"><Input value={f.funding_currency} onChange={(e) => setF({ ...f, funding_currency: e.target.value })} maxLength={3} /></Field>
          <Field label="Amount"><Input type="number" value={f.amount} onChange={(e) => setF({ ...f, amount: e.target.value })} data-testid="ts-pay-amount" /></Field>
          <Field label="Purpose"><Select value={f.purpose} onChange={(e) => setF({ ...f, purpose: e.target.value })} options={meta.purposes} /></Field>
        </div>
        <p className="text-xs text-zinc-500">Sandbox scenarios by amount cents: .13 held for review · .66 returned after payout · .40 submission timeout (reconciled before any retry) · account of all zeros fails verification.</p>
        <Btn onClick={quote} data-testid="ts-pay-quote-btn">Compare & quote</Btn>
      </div>
      {q && <QuoteCard q={q} units={UNITS} busy={busy} onAccept={accept} onRefresh={quote} />}
    </div>
  );
};

export const Cards = ({ meta }) => {
  const [cards, setCards] = useState([]);
  const [f, setF] = useState({ usage: 'single_use', currency: 'USD', limit: '500', expires_in_days: 30, purpose: 'software_licences', merchant: '' });
  const load = () => call('/ts/cards').then((d) => setCards(d.cards)).catch(() => {});
  useEffect(() => { load(); }, []);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const issue = async () => {
    try { await call('/ts/cards', 'POST', { usage: f.usage, currency: f.currency, spend_limit_minor: Math.round(Number(f.limit) * 100), expires_in_days: Number(f.expires_in_days), purpose: f.purpose, merchant: f.merchant }); toast.success('Virtual card issued (simulated)'); load(); } catch (e) { toast.error(e.message); }
  };
  const charge = async (c) => {
    const amt = window.prompt('Simulated charge amount', '100'); if (!amt) return;
    try { await call(`/ts/cards/${c.card_id}/simulate-charge`, 'POST', { amount_minor: Math.round(Number(amt) * 100) }); toast.success('Charge authorized'); load(); } catch (e) { toast.error(e.message); }
  };
  return (
    <div className="space-y-5 max-w-4xl" data-testid="ts-cards">
      <p className="text-xs text-zinc-500">Three separate methods: card funding (Buy FX → stripe-card), payouts to eligible cards (Visa Direct / Mastercard Move — Partner Onboarding), and business virtual cards for card-accepting merchants (below, simulated issuer).</p>
      <div className="grid sm:grid-cols-3 gap-3">
        <Field label="Usage"><Select value={f.usage} onChange={set('usage')} options={['single_use', 'reusable']} data-testid="ts-card-usage" /></Field>
        <Field label="Currency"><Select value={f.currency} onChange={set('currency')} options={['USD', 'EUR']} /></Field>
        <Field label="Spend limit"><Input type="number" value={f.limit} onChange={set('limit')} data-testid="ts-card-limit" /></Field>
        <Field label="Expires in days"><Input type="number" value={f.expires_in_days} onChange={set('expires_in_days')} /></Field>
        <Field label="Purpose"><Select value={f.purpose} onChange={set('purpose')} options={meta.purposes} /></Field>
        <Field label="Merchant"><Input value={f.merchant} onChange={set('merchant')} data-testid="ts-card-merchant" /></Field>
      </div>
      <Btn onClick={issue} data-testid="ts-card-issue">Request virtual card</Btn>
      {cards.map((c) => (
        <div key={c.card_id} className="border border-white/15 p-4 flex flex-wrap items-center gap-4" data-testid={`ts-card-${c.card_id}`}>
          <span className="font-mono">{c.masked_pan}</span><Status s="Sandbox" /><span className="text-xs text-zinc-400">{c.issuer} · {c.network} · {c.usage} · exp {c.expires_at}</span>
          <span className="font-mono text-xs">{major(c.spent_minor, c.currency)} / {major(c.spend_limit_minor, c.currency)}</span><span className="text-xs uppercase">{c.status}</span>
          {c.status === 'active' && <button onClick={() => charge(c)} className="text-[11px] uppercase tracking-[0.2em] border border-white/30 px-3 h-8 hover:bg-white hover:text-black" data-testid="ts-card-charge">Simulate charge</button>}
        </div>
      ))}
    </div>
  );
};
