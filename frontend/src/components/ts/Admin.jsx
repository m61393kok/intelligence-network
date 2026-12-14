import React, { useEffect, useState } from 'react';
import { toast } from 'sonner';
import { call, Status, major } from '../gm/common';
import { Btn } from './Basics';

const LABEL = { quote_accepted: 'Quote accepted', compliance_review: 'Compliance review', funded: 'Funding / card authorization', submitted: 'Submitted to provider',
  processing: 'Provider processing', paid_out: 'Paid out / credited', settled: 'Settlement confirmed', held: 'Held for review', failed: 'Failed',
  returned: 'Returned', cancelled: 'Cancelled', refunded: 'Refunded', chargeback: 'Chargeback' };

export const Track = ({ payments, reload }) => {
  const act = async (p, a) => { try { await call(`/ts/payments/${p.payment_id}/${a}`, 'POST'); toast.success('Done'); reload(); } catch (e) { toast.error(e.message); } };
  if (!payments.length) return <p className="text-zinc-500" data-testid="ts-track-empty">No transactions yet.</p>;
  return (
    <div className="space-y-3" data-testid="ts-track">
      {payments.map((p) => (
        <div key={p.payment_id} className="border border-white/15 p-4" data-testid={`ts-payment-${p.payment_id}`}>
          <div className="flex flex-wrap items-center gap-3">
            <span className="font-semibold">{p.kind.replace('_', ' ')}</span>
            <span className="font-mono text-sm">{major(p.amount_minor, p.funding_currency)} → {major(p.target_amount_minor, p.target_currency)}</span>
            <span className="text-[10px] uppercase tracking-[0.2em] bg-white text-black px-2 py-0.5" data-testid="ts-payment-status">{(LABEL[p.status] || p.status).toUpperCase()}</span>
            {p.simulated && <Status s="Sandbox" />}
            <span className="text-xs text-zinc-500 font-mono">ref {p.provider_ref || '—'} · idem {p.idempotency_key.slice(0, 18)}</span>
          </div>
          <ol className="mt-3 grid sm:grid-cols-2 lg:grid-cols-4 gap-2">
            {p.milestones.map((m, i) => (
              <li key={i} className={`text-xs border p-2 ${m.out_of_order ? 'border-dashed border-zinc-700 text-zinc-600' : 'border-white/10'}`} data-testid={`ts-milestone-${m.stage}`}>
                <p className="font-semibold">{LABEL[m.stage] || m.stage}{m.out_of_order ? ' (out of order, ignored)' : ''}</p>
                <p className="font-mono text-[10px] text-zinc-500">{new Date(m.at).toLocaleString()}</p>
                {m.reason && <p className="text-zinc-400">{m.reason}</p>}
                {m.beneficiary_credit_confirmation && <p className="font-mono text-[10px]">credit {m.beneficiary_credit_confirmation}</p>}
                {m.settlement_ref && <p className="font-mono text-[10px]">settlement {m.settlement_ref}</p>}
              </li>
            ))}
          </ol>
          <div className="flex flex-wrap gap-3 mt-3 text-[11px] uppercase tracking-[0.2em]">
            {p.invoice_id && <a href={`${process.env.REACT_APP_BACKEND_URL}/api/ts/invoices/${p.invoice_id}`} className="underline" data-testid="ts-payment-invoice">Invoice</a>}
            <span className="text-zinc-500">Fees {p.fees.map((f) => major(f.amount_minor, p.funding_currency)).join(' + ')} · approvals {p.approvals.length}{p.card ? ` · card ${p.card.brand} •••• ${p.card.last4}` : ''}</span>
            {p.status === 'submission_unknown' && <button onClick={() => act(p, 'reconcile')} className="underline" data-testid="ts-payment-reconcile">Reconcile with provider</button>}
            {p.status === 'awaiting_second_approval' && <button onClick={() => act(p, 'approve')} className="underline" data-testid="ts-payment-approve">Second approval</button>}
            {['awaiting_second_approval', 'awaiting_card_funding', 'held'].includes(p.status) && <button onClick={() => act(p, 'cancel')} className="underline" data-testid="ts-payment-cancel">Cancel</button>}
          </div>
        </div>
      ))}
    </div>
  );
};

const Routes = ({ routes, needs, reload }) => {
  const set = async (r, status) => {
    try { await call(`/ts/admin/routes/${r.route_id}`, 'PUT', { status, activation: r.activation }); toast.success('Route updated'); reload(); } catch (e) { toast.error(e.message); }
  };
  return (
    <div className="space-y-2" data-testid="ts-admin-routes">
      {routes.map((r) => (
        <div key={r.route_id} className="border border-white/10 p-3 text-sm" data-testid={`ts-admin-route-${r.route_id}`}>
          <div className="flex flex-wrap items-center gap-3"><span className="font-mono">{r.route_id}</span><Status s={r.status} /><span className="text-zinc-400">{r.provider}</span>
            <select value={r.status} onChange={(e) => set(r, e.target.value)} className="bg-black border border-white/20 text-xs h-8 ml-auto" data-testid={`ts-route-status-${r.route_id}`}>
              {['Live', 'Sandbox', 'Partner Onboarding', 'Unavailable'].map((s) => <option key={s}>{s}</option>)}
            </select>
          </div>
          <p className="text-xs text-zinc-500 mt-1">Checklist: {Object.entries(r.activation).map(([k, v]) => `${v ? '✓' : '✗'} ${k.replace(/_/g, ' ')}`).join(' · ')}</p>
          <p className="text-xs text-zinc-400 mt-1">Needed to activate: {needs[r.route_id]}</p>
        </div>
      ))}
    </div>
  );
};

export const Admin = () => {
  const [o, setO] = useState(null);
  const [m, setM] = useState(null);
  const [roster, setRoster] = useState(null);
  const [filter, setFilter] = useState('');
  const [checks, setChecks] = useState({});
  const load = () => Promise.all([call('/ts/admin/overview'), call('/ts/admin/coverage-matrix'), call('/gm/admin/roster-check')]).then(([a, b, c]) => { setO(a); setM(b); setRoster(c); }).catch((e) => toast.error(e.message));
  useEffect(() => { load(); }, []);
  if (!o || !m) return <p className="text-zinc-500">Loading admin…</p>;
  const kyb = async (org, decision) => {
    const c = checks[org.org_id] || {};
    try {
      await call(`/ts/admin/orgs/${org.org_id}/kyb`, 'POST', { decision, sanctions: c.sanctions || 'pending', pep: c.pep || 'pending',
        jurisdiction_verified: !!c.jurisdiction_verified, provider_entity_approved: !!c.provider_entity_approved });
      toast.success(`KYB ${decision}`); load();
    } catch (e) { toast.error(e.message); }
  };
  const setCheck = (id, k, v) => setChecks({ ...checks, [id]: { ...(checks[id] || {}), [k]: v } });
  const declined = async () => { const r = await call('/ts/test/declined-card', 'POST'); toast(r.declined ? `Card declined: ${r.decline_code || r.code}` : 'Unexpected approval'); };
  const dual = async () => { await call(`/ts/admin/settings?dual_approval=${!o.settings.dual_approval}&threshold_major=${o.settings.dual_approval_threshold_major}`, 'PUT'); load(); };
  const rows = m.rows.filter((r) => !filter || r.country.toLowerCase().includes(filter.toLowerCase()) || r.region.toLowerCase() === filter.toLowerCase());
  return (
    <div className="space-y-8" data-testid="ts-admin">
      <section><h3 className="text-[11px] uppercase tracking-[0.3em] text-zinc-400 mb-2">Roster check</h3>
        <p className="text-sm font-mono" data-testid="ts-roster-check">{roster.present}/{roster.expected} present · missing {roster.missing.length} · duplicates {roster.duplicates.length} · Australia records {roster.australia_canonical_records} · Kush in country table {roster.kush_in_country_table} · Kush org profile {roster.kush_profile}</p>
        <p className="text-[10px] font-mono text-zinc-500">{roster.roster_source} · {roster.retrieved_at}</p></section>
      <section><h3 className="text-[11px] uppercase tracking-[0.3em] text-zinc-400 mb-2">KYB queue</h3>
        {o.orgs.map((g) => (
          <div key={g.org_id} className="flex flex-wrap items-center gap-3 border-b border-white/5 py-2 text-sm" data-testid={`ts-admin-org-${g.org_id}`}>
            <span className="font-semibold">{g.legal_name}</span><span className="text-xs text-zinc-500">{g.jurisdiction} · {g.customer_type} · {g.kyb_status}</span>
            {g.kyb_status !== 'approved' && (
              <span className="flex flex-wrap items-center gap-3 text-xs" data-testid={`ts-kyb-checks-${g.org_id}`}>
                {['sanctions', 'pep'].map((k) => (
                  <select key={k} value={checks[g.org_id]?.[k] || 'pending'} onChange={(e) => setCheck(g.org_id, k, e.target.value)} className="bg-black border border-white/20 h-8" data-testid={`ts-kyb-${k}-${g.org_id}`}>
                    {['pending', 'clear', 'hit'].map((v) => <option key={v} value={v}>{k.toUpperCase()}: {v}</option>)}
                  </select>
                ))}
                {[['jurisdiction_verified', 'Jurisdiction verified'], ['provider_entity_approved', 'Provider-approved entity']].map(([k, l]) => (
                  <label key={k} className="flex items-center gap-1"><input type="checkbox" checked={!!checks[g.org_id]?.[k]} onChange={(e) => setCheck(g.org_id, k, e.target.checked)} data-testid={`ts-kyb-${k}-${g.org_id}`} />{l}</label>
                ))}
                <Btn onClick={() => kyb(g, 'approved')} data-testid={`ts-kyb-approve-${g.org_id}`}>Approve KYB</Btn>
              </span>
            )}
            {g.kyb_status !== 'rejected' && <button onClick={() => kyb(g, 'rejected')} className="text-xs underline">Reject</button>}
          </div>
        ))}</section>
      <section><h3 className="text-[11px] uppercase tracking-[0.3em] text-zinc-400 mb-2">Reconciliation queue ({o.recon_queue.length} open)</h3>
        {o.recon_queue.map((q) => (
          <div key={q.item_id} className="flex flex-wrap gap-3 text-xs border-b border-white/5 py-2" data-testid={`ts-recon-${q.item_id}`}>
            <span className="font-mono uppercase">{q.type.replace(/_/g, ' ')}</span><span className="text-zinc-500">{q.payment_id || q.event?.provider_ref || q.reason}</span>
            <button onClick={() => call(`/ts/admin/recon/${q.item_id}/resolve`, 'POST').then(load)} className="underline ml-auto">Resolve</button>
          </div>
        ))}</section>
      <section className="flex flex-wrap gap-3 items-center">
        <Btn onClick={dual} data-testid="ts-dual-toggle">Dual approval: {o.settings.dual_approval ? 'ON' : 'OFF'}</Btn>
        <Btn onClick={declined} data-testid="ts-declined-demo">Test declined card (Stripe test)</Btn>
      </section>
      <section><h3 className="text-[11px] uppercase tracking-[0.3em] text-zinc-400 mb-2">Provider capability matrix</h3><Routes routes={m.routes} needs={m.activation_needs} reload={load} /></section>
      <section><h3 className="text-[11px] uppercase tracking-[0.3em] text-zinc-400 mb-2">Coverage matrix ({rows.length})</h3>
        <input value={filter} onChange={(e) => setFilter(e.target.value)} placeholder="Filter by country or region" className="bg-black border border-white/20 h-9 px-3 text-sm mb-2 w-72" data-testid="ts-matrix-filter" />
        <div className="overflow-x-auto max-h-[600px]">
          <table className="w-full text-xs" data-testid="ts-coverage-matrix">
            <thead className="text-zinc-500 text-left"><tr><th className="p-2">Country</th><th>Data sources</th><th>Freshness</th><th>Corridors / methods / partner / status</th></tr></thead>
            <tbody>{rows.map((r) => (
              <tr key={r.iso2} className="border-t border-white/5 align-top">
                <td className="p-2">{r.country}<br /><span className="font-mono text-zinc-500">{r.iso2} · {r.currency || '—'}</span></td>
                <td className="p-2 text-zinc-400">{r.data_sources.join(', ')}</td>
                <td className="p-2"><div className="flex flex-wrap gap-1">{Object.entries(r.freshness).map(([k, s]) => <span key={k} className="text-[9px] text-zinc-500">{k}<Status s={s} /></span>)}</div></td>
                <td className="p-2">{r.corridors.map((c) => <div key={c.route_id} className="flex gap-2 items-center"><span className="font-mono">{c.method}</span><Status s={c.status} /><span className="text-zinc-500 truncate max-w-[240px]">{c.partner}</span></div>)}</td>
              </tr>
            ))}</tbody>
          </table>
        </div></section>
    </div>
  );
};
