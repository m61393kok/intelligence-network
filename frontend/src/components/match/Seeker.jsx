import React, { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { toast } from 'sonner';
import { Loader2, Briefcase } from 'lucide-react';
import { call } from './api';

const fmt = (n) => `$${Number(n).toLocaleString('en-US')}`;

export const useCheckoutReturn = (param, path, onDone, okText) => {
  const [params, setParams] = useSearchParams();
  useEffect(() => {
    const sid = params.get(param);
    if (!sid) return undefined;
    let tries = 0;
    let timer;
    const poll = async () => {
      try {
        const d = await call(`${path}/${sid}`);
        if (d.active || d.status === 'paid') { toast.success(okText, { id: param }); setParams({}, { replace: true }); onDone(); return; }
      } catch (e) { /* retry */ }
      if (++tries >= 15) { toast('Payment still processing — refresh in a minute', { id: param }); setParams({}, { replace: true }); return; }
      timer = setTimeout(poll, 2000);
    };
    poll();
    return () => clearTimeout(timer);
  }, [params, setParams, param, path, onDone, okText]);
};

export const SeekerPlans = ({ tier, reason, onChanged }) => {
  const [data, setData] = useState(null);
  const [busy, setBusy] = useState('');
  useEffect(() => { call('/seeker/plans').then(setData).catch(() => {}); }, []);
  const buy = async (key) => {
    setBusy(key);
    try {
      const d = await call('/seeker/checkout', 'POST', { lookup_key: key, origin_url: window.location.origin });
      if (d.switched) { toast.success(`Switched to ${d.plan_name}`); onChanged(); setBusy(''); return; }
      window.location.href = d.checkout_url;
    } catch (e) { toast.error(e.message); setBusy(''); }
  };
  if (!data) return <Loader2 className="w-5 h-5 animate-spin" />;
  return (
    <section className="border border-white/15 p-6 sm:p-8" data-testid="seeker-plans">
      <p className="flex items-center gap-2 text-[10px] uppercase tracking-[0.4em] text-zinc-500"><Briefcase size={12} />Capital Seeker</p>
      <h2 className="text-2xl font-bold mt-3">{reason === 'seeker_upgrade' ? 'Your project range needs a different plan' : 'Companies match with a Capital Seeker plan'}</h2>
      <p className="text-zinc-400 text-sm mt-2 max-w-2xl">Get AI-ranked introductions to investors and customers, podcast features, and Road Show booking. Your plan follows your project range.</p>
      <div className="grid md:grid-cols-2 gap-4 mt-6">
        {Object.entries(data.tiers).map(([k, t]) => {
          const plans = data.plans.filter((p) => p.tier === k);
          const mine = tier === k;
          return (
            <div key={k} className={`border p-5 ${mine ? 'border-white' : 'border-white/10 opacity-60'}`} data-testid={`seeker-tier-${k}`}>
              <p className="text-sm font-semibold">{t.label}</p>
              {plans.map((p) => (
                <div key={p.lookup_key} className="flex items-center justify-between mt-4 gap-3">
                  <span className="font-mono text-lg">{fmt(p.amount)}<span className="text-xs text-zinc-500">/{p.interval === 'month' ? 'mo' : 'yr'}</span></span>
                  <button type="button" disabled={!mine || !!busy} onClick={() => buy(p.lookup_key)} data-testid={`seeker-subscribe-${p.lookup_key}`}
                    className="bg-white text-black px-4 h-10 text-[11px] uppercase tracking-[0.2em] font-semibold hover:bg-zinc-200 disabled:opacity-30 flex items-center gap-2">
                    {busy === p.lookup_key && <Loader2 className="w-3 h-3 animate-spin" />}{p.interval === 'month' ? 'Monthly' : 'Yearly'}
                  </button>
                </div>
              ))}
              {!mine && <p className="text-[11px] text-zinc-500 mt-3">{tier ? 'Not your project range' : 'Pick your project range on your profile'}</p>}
            </div>
          );
        })}
      </div>
    </section>
  );
};

export const SeekerBar = ({ onChanged }) => {
  const [me, setMe] = useState(null);
  useEffect(() => { call('/seeker/me').then(setMe).catch(() => {}); }, []);
  const sub = me?.subscription;
  if (!sub) return null;
  const portal = async () => {
    try { const d = await call('/seeker/portal', 'POST', { origin_url: window.location.origin }); window.location.href = d.url; } catch (e) { toast.error(e.message); }
  };
  return (
    <div className="flex flex-wrap items-center gap-3 border border-white/10 px-4 py-3 mb-6 text-xs" data-testid="seeker-bar">
      <Briefcase size={14} />
      <span className="text-white" data-testid="seeker-plan-name">{sub.plan_name}</span>
      <span className="font-mono text-zinc-400">{fmt(sub.amount)}/{sub.interval === 'month' ? 'mo' : 'yr'}{sub.cancel_at_period_end ? ' · ends at period end' : ''}</span>
      <button type="button" onClick={portal} className="ml-auto underline text-zinc-300 hover:text-white" data-testid="seeker-manage-billing">Manage billing</button>
    </div>
  );
};
