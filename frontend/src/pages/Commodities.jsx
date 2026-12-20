import React, { useCallback, useEffect, useState } from 'react';
import { toast } from 'sonner';
import { Loader2, Flame, Gem, Wheat } from 'lucide-react';
import { useAuth } from '../App';
import { call } from '../components/gm/common';
import { Shell, Field, inp, StatusSelect } from '../components/svc/Shell';
import { CommodityTicker } from '../components/svc/Extras';

const ICON = { Energy: Flame, Metals: Gem, Agriculture: Wheat };
const UNITS = ['MT', 'barrels', 'troy oz', 'kg', 'MMBtu', 'cargo'];
const EMPTY = { side: 'buy', commodity: '', quantity: '', unit: 'MT', specification: '', incoterm: 'FOB', location: '', delivery_window: '', target_price: '', company: '', contact_name: '', email: '', phone: '', country: '', notes: '', website: '' };

const Admin = () => {
  const [rows, setRows] = useState([]);
  const load = useCallback(() => call('/commodities/admin').then((d) => setRows(d.rfqs)).catch(() => {}), []);
  useEffect(() => { load(); }, [load]);
  return (
    <section className="mt-16 border border-white/30 p-6" data-testid="rfq-admin">
      <h2 className="text-lg font-bold">RFQ desk · admin</h2>
      <div className="mt-4 space-y-2 text-xs">
        {rows.map((r) => (
          <div key={r.rfq_id} className="border border-white/10 p-3 flex flex-wrap gap-3 items-start" data-testid={`rfq-admin-${r.rfq_id}`}>
            <div className="flex-1 min-w-0">
              <p className="text-white text-sm"><b className="uppercase">{r.side}</b> {r.quantity.toLocaleString('en-US')} {r.unit} {r.commodity} · {r.incoterm} {r.location} · {r.delivery_window}{r.target_price ? ` · target ${r.target_price}` : ''}</p>
              <p className="text-zinc-400">{r.company} ({r.country}) · {r.contact_name} · <a href={`mailto:${r.email}`} className="underline">{r.email}</a> {r.phone}</p>
              {(r.specification || r.notes) && <p className="text-zinc-300 mt-1">{r.specification} {r.notes}</p>}
            </div>
            <StatusSelect value={r.status} onChange={(s) => call(`/commodities/admin/${r.rfq_id}`, 'POST', { status: s }).then(load)} testid={`rfq-status-${r.rfq_id}`} />
          </div>
        ))}
        {!rows.length && <p className="text-zinc-500">No RFQs yet.</p>}
      </div>
    </section>
  );
};

export default function Commodities() {
  const { user } = useAuth();
  const [info, setInfo] = useState(null);
  const [f, setF] = useState(EMPTY);
  const [busy, setBusy] = useState(false);
  const [sent, setSent] = useState(null);
  const [mine, setMine] = useState([]);
  useEffect(() => { call('/commodities').then(setInfo); if (user) call('/commodities/rfq/mine').then((d) => setMine(d.rfqs)).catch(() => {}); }, [user, sent]);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    try { const d = await call('/commodities/rfq', 'POST', { ...f, quantity: Number(f.quantity) }); setSent(d.rfq_id); setF(EMPTY); } catch (err) { toast.error(err.message); } finally { setBusy(false); }
  };
  return (
    <Shell testid="commodities-page">
      <p className="text-[10px] uppercase tracking-[0.4em] text-zinc-500">Services · International brokerage</p>
      <h1 className="text-4xl sm:text-5xl lg:text-6xl font-bold tracking-tight mt-4">Commodity Brokerage</h1>
      <p className="text-zinc-400 mt-6 max-w-2xl">Energy, metals and agricultural commodities. Tell us what you want to buy or sell; our desk sources and qualifies counterparties and comes back with offers.</p>
      <div className="grid md:grid-cols-3 gap-4 mt-12">
        {info && Object.entries(info.groups).map(([g, items]) => { const I = ICON[g]; return (
          <div key={g} className="border border-white/15 p-6" data-testid={`commodity-group-${g.toLowerCase()}`}>
            <p className="flex items-center gap-2 font-semibold"><I size={16} />{g}</p>
            <p className="text-sm text-zinc-400 mt-3">{items.join(' · ')}</p>
          </div>
        ); })}
      </div>
      <CommodityTicker />
      <section className="mt-16 max-w-4xl" data-testid="rfq-form-section">
        <h2 className="text-[11px] uppercase tracking-[0.35em] text-zinc-400">Request for quote</h2>
        {sent && <p className="mt-6 border border-white p-5" data-testid="rfq-sent">RFQ {sent} received. Our desk reviews it and replies by email, usually within one business day.</p>}
        <form onSubmit={submit} className="grid sm:grid-cols-3 gap-4 mt-6">
          <Field label="I want to"><div className="flex gap-2">{['buy', 'sell'].map((s) => <button key={s} type="button" onClick={() => setF({ ...f, side: s })} data-testid={`rfq-side-${s}`} className={`flex-1 h-11 border uppercase text-xs tracking-[0.2em] ${f.side === s ? 'bg-white text-black' : 'border-white/20'}`}>{s}</button>)}</div></Field>
          <Field label="Commodity"><select required value={f.commodity} onChange={set('commodity')} className={inp} data-testid="rfq-commodity"><option value="">Choose…</option>
            {info && Object.entries(info.groups).map(([g, items]) => <optgroup key={g} label={g}>{items.map((c) => <option key={c}>{c}</option>)}</optgroup>)}</select></Field>
          <div className="grid grid-cols-2 gap-2">
            <Field label="Quantity"><input required type="number" min="0" step="any" value={f.quantity} onChange={set('quantity')} className={`${inp} font-mono`} data-testid="rfq-quantity" /></Field>
            <Field label="Unit"><select value={f.unit} onChange={set('unit')} className={inp} data-testid="rfq-unit">{UNITS.map((u) => <option key={u}>{u}</option>)}</select></Field>
          </div>
          <Field label="Incoterm"><select value={f.incoterm} onChange={set('incoterm')} className={inp} data-testid="rfq-incoterm">{(info?.incoterms || []).map((u) => <option key={u}>{u}</option>)}</select></Field>
          <Field label="Port / location"><input required value={f.location} onChange={set('location')} placeholder="e.g. Rotterdam" className={inp} data-testid="rfq-location" /></Field>
          <Field label="Delivery window"><input required value={f.delivery_window} onChange={set('delivery_window')} placeholder="e.g. Mar–Apr 2027" className={inp} data-testid="rfq-window" /></Field>
          <div className="sm:col-span-2"><Field label="Quality / specification"><input value={f.specification} onChange={set('specification')} placeholder="e.g. Grade I, 99.99% purity, EN590 10ppm" className={inp} data-testid="rfq-spec" /></Field></div>
          <Field label="Target price (optional)"><input value={f.target_price} onChange={set('target_price')} placeholder="e.g. Platts −$2" className={inp} data-testid="rfq-target" /></Field>
          <Field label="Company"><input required value={f.company} onChange={set('company')} className={inp} data-testid="rfq-company" /></Field>
          <Field label="Country"><input required value={f.country} onChange={set('country')} className={inp} data-testid="rfq-country" /></Field>
          <Field label="Contact name"><input required value={f.contact_name} onChange={set('contact_name')} className={inp} data-testid="rfq-contact" /></Field>
          <Field label="Email"><input required type="email" value={f.email} onChange={set('email')} className={inp} data-testid="rfq-email" /></Field>
          <Field label="Phone (optional)"><input value={f.phone} onChange={set('phone')} className={inp} data-testid="rfq-phone" /></Field>
          <div className="sm:col-span-3"><Field label="Notes"><textarea rows={3} value={f.notes} onChange={set('notes')} className="w-full bg-black border border-white/20 p-3 text-sm" data-testid="rfq-notes" /></Field></div>
          <input type="text" tabIndex={-1} autoComplete="off" value={f.website} onChange={set('website')} className="hidden" aria-hidden="true" />
          <button type="submit" disabled={busy} className="bg-white text-black h-12 px-8 text-[11px] uppercase tracking-[0.3em] font-semibold sm:w-fit flex items-center gap-2" data-testid="rfq-submit">{busy && <Loader2 className="w-4 h-4 animate-spin" />}Submit RFQ</button>
        </form>
        <p className="text-[11px] text-zinc-600 mt-4">{info?.note}</p>
        {mine.length > 0 && <div className="mt-8 text-xs space-y-1" data-testid="rfq-mine">{mine.map((r) => <p key={r.rfq_id}>{r.rfq_id} · {r.side} {r.quantity} {r.unit} {r.commodity} · <span className="text-zinc-400">{r.status}</span></p>)}</div>}
      </section>
      {user?.is_admin && <Admin />}
    </Shell>
  );
}
