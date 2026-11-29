import React, { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { CheckCircle, XCircle, Loader2 } from 'lucide-react';

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

const Shell = ({ icon, title, text, testId }) => (
  <div className="min-h-screen bg-black flex items-center justify-center p-6" data-testid={testId}>
    <div className="max-w-md w-full border border-zinc-800 p-10 text-center">
      <div className="flex justify-center mb-6 text-white">{icon}</div>
      <h1 className="text-3xl font-bold text-white mb-3" data-testid="payment-result-title">{title}</h1>
      <p className="text-zinc-400 mb-8" data-testid="payment-result-text">{text}</p>
      <Link to="/membership" data-testid="payment-back-link"
        className="inline-block bg-white text-black px-6 py-3 text-xs uppercase tracking-[0.2em] hover:bg-zinc-200 transition-colors">
        Back to Membership
      </Link>
    </div>
  </div>
);

export function PaymentSuccess() {
  const [params] = useSearchParams();
  const [state, setState] = useState('checking');

  useEffect(() => {
    const sessionId = params.get('session_id');
    if (!sessionId) { setState('error'); return; }
    let attempts = 0;
    let timer;
    const poll = async () => {
      try {
        const res = await fetch(`${API}/payments/status/${sessionId}`);
        if (res.status === 404) return setState('error');
        const data = await res.json();
        if (data.payment_status === 'paid') return setState('paid');
        if (['expired', 'failed'].includes(data.payment_status)) return setState('error');
      } catch (e) { /* retry */ }
      if (++attempts >= 15) return setState('timeout');
      timer = setTimeout(poll, 2000);
    };
    poll();
    return () => clearTimeout(timer);
  }, [params]);

  if (state === 'paid') return <Shell testId="payment-success" icon={<CheckCircle className="w-14 h-14" />} title="Welcome to the Inner Ranks" text="Your membership is active. Premium intelligence is now unlocked." />;
  if (state === 'error') return <Shell testId="payment-error" icon={<XCircle className="w-14 h-14" />} title="Payment not completed" text="We couldn't confirm your payment. No charge was made." />;
  if (state === 'timeout') return <Shell testId="payment-pending" icon={<Loader2 className="w-14 h-14" />} title="Still processing" text="Your payment is taking longer than usual. Check your membership page shortly." />;
  return <Shell testId="payment-checking" icon={<Loader2 className="w-14 h-14 animate-spin" />} title="Confirming payment" text="Verifying your subscription with Stripe..." />;
}

export function PaymentCancel() {
  return <Shell testId="payment-cancel" icon={<XCircle className="w-14 h-14" />} title="Checkout cancelled" text="No worries — you weren't charged. Pick a plan whenever you're ready." />;
}
