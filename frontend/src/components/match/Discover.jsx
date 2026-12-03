import React, { useCallback, useEffect, useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { toast } from 'sonner';
import { Check, Heart, Loader2, Sparkles, X } from 'lucide-react';
import { call, amountLine, ROLE_LABEL } from './api';

const ScoreDial = ({ score }) => (
  <div className="relative w-24 h-24 shrink-0" data-testid="suggestion-score">
    <svg viewBox="0 0 36 36" className="w-24 h-24 -rotate-90">
      <circle cx="18" cy="18" r="15.9" fill="none" stroke="rgba(255,255,255,0.12)" strokeWidth="2" />
      <circle cx="18" cy="18" r="15.9" fill="none" stroke="#fff" strokeWidth="2" strokeDasharray={`${score} 100`} strokeLinecap="round" />
    </svg>
    <div className="absolute inset-0 flex flex-col items-center justify-center">
      <span className="font-mono text-2xl font-bold">{score}</span>
      <span className="text-[8px] uppercase tracking-[0.25em] text-zinc-500">% fit</span>
    </div>
  </div>
);

const SuggestionCard = ({ s, onDecide, busy }) => (
  <motion.div key={s.profile_id} initial={{ opacity: 0, x: 40 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -60 }}
    className="border border-white/15 bg-zinc-950 p-6 sm:p-8" data-testid={`suggestion-card-${s.profile_id}`}>
    <div className="flex items-start gap-6">
      <ScoreDial score={s.score} />
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-2 mb-2">
          <span className="text-[10px] uppercase tracking-[0.3em] border border-white/30 px-2 py-0.5">{ROLE_LABEL[s.role]}</span>
          {s.likes_you && <span className="text-[10px] uppercase tracking-[0.3em] bg-white text-black px-2 py-0.5 flex items-center gap-1" data-testid="suggestion-likes-you"><Heart className="w-3 h-3" />Likes you</span>}
        </div>
        <h3 className="text-2xl font-bold tracking-tight" data-testid="suggestion-name">{s.name}</h3>
        <p className="text-zinc-300 mt-1">{s.headline}</p>
      </div>
    </div>
    <p className="mt-6 text-sm text-white flex gap-2 border-l-2 border-white pl-3" data-testid="suggestion-reason"><Sparkles className="w-4 h-4 shrink-0 mt-0.5" />{s.reason}</p>
    <p className="mt-5 text-sm text-zinc-400 leading-relaxed">{s.about}</p>
    <div className="mt-5 flex flex-wrap gap-x-6 gap-y-2 font-mono text-xs text-zinc-400">
      <span>{amountLine(s)}</span><span>{s.region}</span><span>{s.stage || (s.stages || []).join(' · ')}</span><span>{s.sectors.join(' · ')}</span>
    </div>
    <div className="mt-8 grid grid-cols-2 gap-3">
      <button disabled={busy} onClick={() => onDecide(s, 'no')} data-testid="suggestion-pass-btn"
        className="h-12 border border-white/30 text-xs uppercase tracking-[0.25em] flex items-center justify-center gap-2 hover:border-white transition-colors disabled:opacity-40"><X className="w-4 h-4" />Pass</button>
      <button disabled={busy} onClick={() => onDecide(s, 'yes')} data-testid="suggestion-yes-btn"
        className="h-12 bg-white text-black text-xs uppercase tracking-[0.25em] font-semibold flex items-center justify-center gap-2 hover:bg-zinc-200 transition-colors disabled:opacity-40"><Check className="w-4 h-4" />Interested</button>
    </div>
  </motion.div>
);

export const Discover = ({ onMatched }) => {
  const [items, setItems] = useState(null);
  const [busy, setBusy] = useState(false);
  const load = useCallback(() => call('/match/suggestions').then((d) => setItems(d.suggestions)).catch((e) => { toast.error(e.message); setItems([]); }), []);
  useEffect(() => { load(); }, [load]);

  const decide = async (s, decision) => {
    setBusy(true);
    try {
      const r = await call('/match/decide', 'POST', { profile_id: s.profile_id, decision });
      setItems((prev) => prev.filter((x) => x.profile_id !== s.profile_id));
      if (r.matched) { toast.success(`It's a match with ${s.name}! Check your email.`); onMatched(); }
    } catch (e) { toast.error(e.message); } finally { setBusy(false); }
  };

  if (!items) return <div className="flex items-center gap-3 text-zinc-400 py-16" data-testid="discover-loading"><Loader2 className="w-5 h-5 animate-spin" />AI is scoring your best fits…</div>;
  if (!items.length) return <p className="text-zinc-500 py-16" data-testid="discover-empty">No new profiles to review right now. New companies, investors and customers join every week.</p>;
  return (
    <div className="max-w-2xl" data-testid="discover-panel">
      <p className="font-mono text-xs text-zinc-500 mb-4" data-testid="discover-count">{items.length} ranked {items.length === 1 ? 'fit' : 'fits'} · a match happens only when both sides say yes</p>
      <AnimatePresence mode="wait"><SuggestionCard key={items[0].profile_id} s={items[0]} onDecide={decide} busy={busy} /></AnimatePresence>
    </div>
  );
};
