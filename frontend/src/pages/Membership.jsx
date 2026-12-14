import React, { useEffect, useState } from 'react';
import DashboardLayout from '../components/layout/DashboardLayout';
import { Button } from '../components/ui/button';
import { toast } from 'sonner';
import { motion } from 'framer-motion';
import { Check, Crown, Loader2, Settings } from 'lucide-react';
import { FoundingCountdown, useFoundingOffer } from '../components/FoundingCountdown';

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

const TIERS = [
  {
    tier: 'insider',
    name: 'WST Insider',
    tagline: 'For operators who want the edge',
    perks: ['Full Premium Vault deep dives', 'Strategic frameworks & playbooks', 'Ad-free long-form episodes', 'Weekly market intelligence brief'],
  },
  {
    tier: 'inner_circle',
    name: 'WST Inner Circle',
    tagline: 'For founders, investors & strategists',
    perks: ['Everything in Insider', 'Early access to every episode', 'Private investor-grade dossiers', 'Priority topic requests'],
  },
];

const PlanCard = ({ locked, plan, price, interval, active, busy, onSelect, index, founding, hasPlan }) => (
  <motion.div
    initial={{ opacity: 0, y: 24 }}
    animate={{ opacity: 1, y: 0 }}
    transition={{ delay: index * 0.1 }}
    data-testid={`plan-card-${plan.tier}`}
    className={`relative border p-8 flex flex-col ${plan.tier === 'inner_circle' ? 'border-white bg-white text-black' : 'border-zinc-800 bg-zinc-950 text-white'}`}
  >
    {plan.tier === 'inner_circle' && (
      <span className="absolute -top-3 left-8 bg-black text-white text-[10px] tracking-[0.3em] uppercase px-3 py-1 border border-white">Most Elite</span>
    )}
    <p className="text-xs tracking-[0.3em] uppercase opacity-60 mb-2">{plan.tagline}</p>
    <h3 className="text-2xl font-bold tracking-tight mb-6">{plan.name}</h3>
    <div className="mb-8" data-testid={`plan-price-${plan.tier}`}>
      {founding && <p className="text-xs uppercase tracking-[0.25em] mb-2" data-testid={`plan-founding-${plan.tier}`}>First month $0 · then</p>}
      <span className="text-5xl font-bold">${Number(price).toLocaleString('en-US')}</span>
      <span className="opacity-60 ml-2">/ {interval}</span>
    </div>
    <ul className="space-y-3 mb-10 flex-1">
      {plan.perks.map((p) => (
        <li key={p} className="flex items-start gap-3 text-sm"><Check className="w-4 h-4 mt-0.5 shrink-0" />{p}</li>
      ))}
    </ul>
    <Button
      data-testid={`subscribe-btn-${plan.tier}`}
      disabled={busy || locked || active || hasPlan}
      onClick={onSelect}
      className={`rounded-none h-12 uppercase tracking-[0.2em] text-xs transition-colors ${plan.tier === 'inner_circle' ? 'bg-black text-white hover:bg-zinc-800' : 'bg-white text-black hover:bg-zinc-200'}`}
    >
      {busy ? <Loader2 className="w-4 h-4 animate-spin" /> : active ? 'Current Plan' : hasPlan ? 'Switch via Manage Plan' : founding ? 'Start Free Month' : 'Subscribe'}
    </Button>
  </motion.div>
);

export default function Membership() {
  const [plans, setPlans] = useState([]);
  const [interval, setInterval] = useState('month');
  const [membership, setMembership] = useState(null);
  const [busy, setBusy] = useState(null);
  const founding = useFoundingOffer();

  const openPortal = async () => {
    setBusy('portal');
    try {
      const res = await fetch(`${API}/payments/portal`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, credentials: 'include',
        body: JSON.stringify({ origin_url: window.location.origin }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'Could not open billing');
      window.location.href = data.url;
    } catch (e) {
      toast.error(e.message);
      setBusy(null);
    }
  };

  useEffect(() => {
    fetch(`${API}/payments/plans`).then((r) => r.json()).then(setPlans).catch(() => {});
    fetch(`${API}/payments/membership`, { credentials: 'include' }).then((r) => r.ok && r.json()).then((d) => d && setMembership(d)).catch(() => {});
  }, []);

  const subscribe = async (lookupKey, tier) => {
    setBusy(tier);
    try {
      const res = await fetch(`${API}/payments/checkout`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify({ lookup_key: lookupKey, origin_url: window.location.origin }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'Checkout failed');
      window.location.href = data.checkout_url;
    } catch (e) {
      toast.error(e.message);
      setBusy(null);
    }
  };

  return (
    <DashboardLayout>
      <div className="space-y-10 p-6 lg:p-10" data-testid="membership-page">
        <div className="flex flex-col md:flex-row md:items-end justify-between gap-6">
          <div>
            <p className="text-xs tracking-[0.4em] uppercase text-zinc-500 mb-3 flex items-center gap-2"><Crown className="w-4 h-4" /> Membership</p>
            <h1 className="text-4xl sm:text-5xl font-bold text-white tracking-tight">Unlock the Intelligence</h1>
            <p className="text-zinc-400 mt-3 max-w-xl">Premium deep dives, frameworks and early access — billed securely through Stripe.</p>
          </div>
          <div className="flex border border-zinc-800" data-testid="billing-interval-toggle">
            {['month', 'year'].map((i) => (
              <button key={i} data-testid={`interval-${i}`} onClick={() => setInterval(i)}
                className={`px-5 py-2 text-xs uppercase tracking-[0.2em] transition-colors ${interval === i ? 'bg-white text-black' : 'text-zinc-400 hover:text-white'}`}>
                {i === 'month' ? 'Monthly' : 'Yearly · 2 months free'}
              </button>
            ))}
          </div>
        </div>

        {!membership?.active && <FoundingCountdown />}

        {membership?.active && (
          <div data-testid="active-membership-banner" className="border border-white p-5 text-white flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <Check className="w-5 h-5 shrink-0" />
              <span>
                You are a <strong>{membership.plan_name}</strong> member ({membership.interval}ly)
                {membership.trialing && <span className="text-zinc-400"> · free founding month</span>}
                {membership.cancel_at_period_end && <span className="text-zinc-400"> · ends at period end</span>}
              </span>
            </div>
            {membership.can_manage && (
              <Button data-testid="manage-plan-btn" onClick={openPortal} disabled={busy === 'portal'}
                className="rounded-none bg-white text-black hover:bg-zinc-200 uppercase tracking-[0.2em] text-xs h-10 px-5">
                {busy === 'portal' ? <Loader2 className="w-4 h-4 animate-spin" /> : <><Settings className="w-4 h-4 mr-2" />Manage Plan</>}
              </Button>
            )}
          </div>
        )}

        <div className="grid md:grid-cols-2 gap-8 max-w-5xl">
          {TIERS.map((plan, idx) => {
            const p = plans.find((x) => x.tier === plan.tier && x.interval === interval);
            if (!p) return null;
            return (
              <PlanCard key={plan.tier} plan={plan} index={idx} price={p.amount} interval={interval}
                active={membership?.active && membership.tier === plan.tier}
                busy={busy === plan.tier} locked={!!busy} onSelect={() => subscribe(p.lookup_key, plan.tier)}
                founding={!!founding && !membership?.active} hasPlan={membership?.active && membership.tier !== plan.tier} />
            );
          })}
        </div>
        <p className="text-xs text-zinc-400">Upgrade, downgrade or cancel any time from Manage Plan. Test mode: use card 4242 4242 4242 4242, any future date, any CVC.</p>
      </div>
    </DashboardLayout>
  );
}
