import React, { useEffect, useState } from 'react';
import { X } from 'lucide-react';

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

export const BreakingBanner = () => {
  const [b, setB] = useState(null);
  const [hidden, setHidden] = useState(false);
  useEffect(() => {
    const load = () => fetch(`${API}/public/breaking`).then((r) => r.json()).then((d) => setB(d.breaking)).catch(() => {});
    load();
    const t = setInterval(load, 300000);
    return () => clearInterval(t);
  }, []);
  if (!b || hidden || sessionStorage.getItem('breaking-dismissed') === b.headline) return null;
  const dismiss = () => { sessionStorage.setItem('breaking-dismissed', b.headline); setHidden(true); };
  return (
    <div className="bg-white text-black" data-testid="breaking-banner">
      <div className="max-w-7xl mx-auto px-6 py-2 flex items-center gap-3 text-sm">
        <span className="flex items-center gap-2 font-mono text-[11px] font-bold uppercase tracking-[0.25em] shrink-0">
          <span className="w-2 h-2 rounded-full bg-black animate-pulse" />Breaking
        </span>
        <a href={b.url} target="_blank" rel="noopener noreferrer" className="flex-1 min-w-0 truncate font-semibold hover:underline underline-offset-4" data-testid="breaking-headline">{b.headline}</a>
        <span className="hidden md:inline font-mono text-[10px] uppercase tracking-wider text-zinc-600 shrink-0" data-testid="breaking-outlets">
          {b.count} outlets · {b.outlets.slice(0, 3).join(', ')}{b.outlets.length > 3 ? '…' : ''}
        </span>
        <button onClick={dismiss} aria-label="Dismiss breaking news" data-testid="breaking-dismiss" className="shrink-0 hover:opacity-60"><X className="w-4 h-4" /></button>
      </div>
    </div>
  );
};
