import React from 'react';
import { Link, useLocation, useSearchParams } from 'react-router-dom';
import { SignIn, SignUp } from '@clerk/react';

const valid = (n) => n && n.startsWith('/') && !n.startsWith('//');
// Clerk's later steps (/sign-in/client-trust, /sign-up/verify-email-address) drop the query string, so remember ?next.
const useNext = () => {
  const [q] = useSearchParams();
  const { pathname } = useLocation();
  const n = q.get('next');
  if (valid(n)) sessionStorage.setItem('auth_next', n);
  else if (pathname === '/sign-in' || pathname === '/sign-up') sessionStorage.removeItem('auth_next');
  const stored = sessionStorage.getItem('auth_next');
  return valid(n) ? n : valid(stored) ? stored : '/dashboard';
};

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
    <div className="flex flex-col items-center justify-center px-2 py-6 sm:p-6 gap-6 overflow-x-hidden">
      <Link to="/" className="lg:hidden text-[11px] tracking-[0.45em] font-semibold">WALL STREET TERMINAL</Link>
      {children}
    </div>
  </div>
);

export function SignInPage() {
  const next = useNext();
  return <Frame testid="sign-in-page"><SignIn routing="path" path="/sign-in" signUpUrl={`/sign-up?next=${encodeURIComponent(next)}`} withSignUp forceRedirectUrl={next} signUpForceRedirectUrl={next} /></Frame>;
}

export function SignUpPage() {
  const next = useNext();
  return <Frame testid="sign-up-page"><SignUp routing="path" path="/sign-up" signInUrl={`/sign-in?next=${encodeURIComponent(next)}`} forceRedirectUrl={next} signInForceRedirectUrl={next} /></Frame>;
}
