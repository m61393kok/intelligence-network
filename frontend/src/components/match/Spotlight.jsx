import React, { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { toast } from 'sonner';
import { Loader2, Star } from 'lucide-react';
import { call } from './api';

const PLANS = [['week', '7 days', '$299.99'], ['month', '30 days', '$499.99']];

export const Spotlight = ({ profile, onActivated }) => {
  const [params, setParams] = useSearchParams();
  const [busy, setBusy] = useState('');
  const until = profile.spotlight_until && new Date(profile.spotlight_until) > new Date() ? new Date(profile.spotlight_until) : null;
  const listed = (profile.seeking || []).includes('listeners');

  useEffect(() => {
    const sid = params.get('spotlight_session');
    if (params.get('spotlight') === 'cancelled') { toast('Spotlight checkout cancelled — you were not charged', { id: 'spotlight-cancel' }); setParams({}, { replace: true }); return; }
    if (!sid) return;
    let tries = 0;
    let timer;
    setBusy('confirm');
    const poll = async () => {
      try {
        const d = await call(`/spotlight/status/${sid}`);
        if (d.payment_status === 'paid') { toast.success('Spotlight is live — you are at the top of the Showcase', { id: 'spotlight-live' }); setBusy(''); setParams({}, { replace: true }); onActivated(d.spotlight_until); return; }
        if (d.payment_status === 'expired') { toast.error('Payment was not completed'); setBusy(''); setParams({}, { replace: true }); return; }
      } catch (e) { /* retry */ }
      if (++tries >= 15) { setBusy(''); toast('Payment still processing — refresh in a minute'); return; }
      timer = setTimeout(poll, 2000);
    };
    poll();
    return () => clearTimeout(timer);
  }, [params, setParams, onActivated]);

  const buy = async (plan) => {
    setBusy(plan);
    try { const d = await call('/spotlight/checkout', 'POST', { plan, origin_url: window.location.origin }); window.location.href = d.checkout_url; } catch (e) { toast.error(e.message); setBusy(''); }
  };

  return (
    <div className="border border-white/20 p-6 mb-8 flex flex-col lg:flex-row lg:items-center gap-5" data-testid="spotlight-card">
      <div className="flex-1">
        <p className="text-[10px] uppercase tracking-[0.35em] text-zinc-500 flex items-center gap-2"><Star className="w-3.5 h-3.5" />Showcase Spotlight</p>
        {until
          ? <p className="mt-2 font-semibold" data-testid="spotlight-active">Your card is pinned to the top of the Showcase until {until.toLocaleDateString('en-US', { month: 'long', day: 'numeric' })}.</p>
          : <p className="mt-2 text-zinc-300 text-sm">Pin your company to the top of the public Showcase with a Spotlight badge, so every listener sees you first.</p>}
        {!listed && <p className="text-xs text-zinc-500 mt-2" data-testid="spotlight-needs-listeners">Turn on “Podcast listeners” in My profile to use the Spotlight.</p>}
      </div>
      {busy === 'confirm' ? <span className="flex items-center gap-2 text-sm" data-testid="spotlight-confirming"><Loader2 className="w-4 h-4 animate-spin" />Confirming payment…</span> : (
        <div className="flex flex-wrap gap-2">
          {PLANS.map(([k, days, price]) => (
            <button key={k} disabled={!listed || !!busy} onClick={() => buy(k)} data-testid={`spotlight-buy-${k}`}
              className="border border-white/40 px-4 h-11 text-[11px] uppercase tracking-[0.2em] hover:bg-white hover:text-black disabled:opacity-40 transition-colors flex items-center gap-2">
              {busy === k && <Loader2 className="w-3.5 h-3.5 animate-spin" />}{until ? 'Extend' : ''} {days} · <span className="font-mono">{price}</span>
            </button>
          ))}
        </div>
      )}
    </div>
  );
};
