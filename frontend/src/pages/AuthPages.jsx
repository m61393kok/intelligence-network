import React from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { SignIn, SignUp } from '@clerk/react';

const safe = (n) => (n && n.startsWith('/') && !n.startsWith('//') ? n : '/dashboard');

const Frame = ({ children, testid }) => (
  <div className="min-h-screen bg-black text-white grid lg:grid-cols-2" data-testid={testid}>
    <div className="hidden lg:flex flex-col justify-between p-14 border-r border-white/10">
      <Link to="/" className="text-[11px] tracking-[0.45em] font-semibold" data-testid="auth-home-link">WALL STREET TERMINAL</Link>
      <div>
        <p className="text-5xl font-bold tracking-tight leading-[1.05]">Market intelligence.<br />Where high tech meets high touch.</p>
        <p className="text-zinc-400 mt-6 max-w-md">Financial market intelligence, AI-powered media and business matchmaking — in one terminal.</p>
      </div>
      <p className="text-[10px] uppercase tracking-[0.3em] text-zinc-600">wallstreetterminal.tv</p>
    </div>
    <div className="flex flex-col items-center justify-center p-6 gap-6">
      <Link to="/" className="lg:hidden text-[11px] tracking-[0.45em] font-semibold">WALL STREET TERMINAL</Link>
      {children}
    </div>
  </div>
);

export function SignInPage() {
  const [q] = useSearchParams();
  const next = safe(q.get('next'));
  return <Frame testid="sign-in-page"><SignIn routing="path" path="/sign-in" signUpUrl={`/sign-up?next=${encodeURIComponent(next)}`} withSignUp forceRedirectUrl={next} signUpForceRedirectUrl={next} /></Frame>;
}

export function SignUpPage() {
  const [q] = useSearchParams();
  const next = safe(q.get('next'));
  return <Frame testid="sign-up-page"><SignUp routing="path" path="/sign-up" signInUrl={`/sign-in?next=${encodeURIComponent(next)}`} forceRedirectUrl={next} signInForceRedirectUrl={next} /></Frame>;
}
