import React, { useCallback, useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { toast } from 'sonner';
import { ArrowLeftRight, Lock } from 'lucide-react';
import DashboardLayout from '../components/layout/DashboardLayout';
import { call, SimBanner } from '../components/gm/common';
import { Onboarding, RouteCheck } from '../components/ts/Basics';
import { BuyFx, PaySupplier, Cards } from '../components/ts/Actions';
import { Track, Admin } from '../components/ts/Admin';

export default function TradeSettlement() {
  const [meta, setMeta] = useState(null);
  const [tab, setTab] = useState('check');
  const [payments, setPayments] = useState([]);
  const [params, setParams] = useSearchParams();
  const loadMeta = useCallback(() => call('/ts/meta').then(setMeta).catch(() => setMeta({ has_access: false })), []);
  const loadPayments = useCallback(() => call('/ts/payments').then((d) => setPayments(d.payments)).catch(() => {}), []);
  useEffect(() => { loadMeta(); }, [loadMeta]);
  useEffect(() => { if (meta?.org) loadPayments(); }, [meta?.org, loadPayments]);
  useEffect(() => {
    if (tab !== 'track') return undefined;
    const t = setInterval(loadPayments, 4000);
    return () => clearInterval(t);
  }, [tab, loadPayments]);
  useEffect(() => {
    const sid = params.get('card_session');
    if (params.get('card') === 'cancelled') { toast('Card checkout cancelled'); setParams({}, { replace: true }); }
    if (!sid) return;
    call(`/ts/card-session/${sid}`).then((d) => { toast.success(`Card funding: ${d.status}`); setTab('track'); loadPayments(); }).catch((e) => toast.error(e.message));
    setParams({}, { replace: true });
  }, [params, setParams, loadPayments]);

  const approved = meta?.org?.kyb_status === 'approved';
  const tabs = [['check', 'Check route'], ['org', 'Organization & KYB'], ['fx', 'Buy foreign currency'], ['supplier', 'Pay a supplier'], ['cards', 'Digital cards'], ['track', 'Track & reconcile']];
  if (meta?.is_admin) tabs.push(['admin', 'Admin']);
  const needsOrg = (k) => ['fx', 'supplier', 'cards'].includes(k) && !approved;
  return (
    <DashboardLayout>
      <div className="p-6 sm:p-10 max-w-7xl space-y-6" data-testid="trade-settlement-page">
        <div>
          <p className="text-[10px] uppercase tracking-[0.4em] text-zinc-500 flex items-center gap-2"><ArrowLeftRight className="w-3.5 h-3.5" />Trade Settlement</p>
          <h1 className="text-4xl sm:text-5xl font-bold tracking-tight mt-3">Africa-first cross-border settlement.</h1>
          <p className="text-zinc-400 mt-3 max-w-3xl text-sm">Buy currency, pay international suppliers and use business cards through eligible routes only. Every route shows its real status — Live, Sandbox, Partner Onboarding or Unavailable.</p>
        </div>
        <SimBanner />
        {!meta ? null : !meta.has_access ? (
          <div className="border border-white/15 p-8 max-w-2xl" data-testid="ts-locked"><Lock className="w-5 h-5 mb-3" /><p className="font-semibold">Trade Settlement is for paying members.</p><p className="text-sm text-zinc-400 mt-1">Organizations must also pass KYB before any transaction.</p><Link to="/membership" className="inline-block mt-4 bg-white text-black px-5 py-2 text-[11px] uppercase tracking-[0.2em]">See plans</Link></div>
        ) : (
          <>
            <div className="flex flex-wrap gap-2 border-b border-white/10 pb-4" data-testid="ts-tabs">
              {tabs.map(([k, l]) => (
                <button key={k} onClick={() => setTab(k)} disabled={needsOrg(k) || (k === 'track' && !meta.org)} data-testid={`ts-tab-${k}`}
                  className={`px-4 py-2 text-[11px] uppercase tracking-[0.2em] border transition-colors disabled:opacity-30 ${tab === k ? 'bg-white text-black border-white' : 'border-white/25 text-zinc-300 hover:text-white'}`}>{l}</button>
              ))}
            </div>
            {!approved && tab !== 'admin' && tab !== 'org' && <p className="text-xs text-zinc-500" data-testid="ts-kyb-hint">{meta.org ? 'KYB review in progress — payment actions unlock once approved.' : 'Register your organization for KYB to unlock payment actions.'}</p>}
            {tab === 'check' && <RouteCheck meta={meta} />}
            {tab === 'org' && <Onboarding meta={meta} reload={loadMeta} />}
            {tab === 'fx' && <BuyFx meta={meta} onDone={() => { setTab('track'); loadPayments(); }} />}
            {tab === 'supplier' && <PaySupplier meta={meta} onDone={() => { setTab('track'); loadPayments(); }} />}
            {tab === 'cards' && <Cards meta={meta} />}
            {tab === 'track' && <Track payments={payments} reload={loadPayments} />}
            {tab === 'admin' && <Admin />}
          </>
        )}
      </div>
    </DashboardLayout>
  );
}
