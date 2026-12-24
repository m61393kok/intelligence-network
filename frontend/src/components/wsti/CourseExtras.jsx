import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { toast } from 'sonner';
import { Award, Check } from 'lucide-react';
import { call } from '../gm/common';

const left = (t) => Math.max(0, new Date(t).getTime() - Date.now());
const pad = (n) => String(n).padStart(2, '0');

export const OfferCountdown = ({ offer, onEnd }) => {
  const [ms, setMs] = useState(left(offer.ends_at));
  useEffect(() => { const id = setInterval(() => { const v = left(offer.ends_at); setMs(v); if (!v) { clearInterval(id); onEnd?.(); } }, 1000); return () => clearInterval(id); }, [offer.ends_at, onEnd]);
  const s = Math.floor(ms / 1000);
  return (
    <div className="mt-8 border border-white bg-white text-black px-5 py-4 flex flex-wrap items-center gap-x-6 gap-y-2" data-testid="wsti-offer-countdown">
      <span className="text-[10px] uppercase tracking-[0.3em] font-semibold">Waitlist launch offer · ${offer.off_usd} off</span>
      <span className="font-mono text-2xl tabular-nums" data-testid="wsti-offer-timer">{pad(Math.floor(s / 3600))}:{pad(Math.floor((s % 3600) / 60))}:{pad(s % 60)}</span>
      <span className="text-xs">left to enroll at ${offer.price_usd.toLocaleString(undefined, { minimumFractionDigits: 2 })}</span>
    </div>
  );
};

export const CourseProgress = ({ courseId }) => {
  const [p, setP] = useState(null);
  const nav = useNavigate();
  useEffect(() => { call(`/institute/courses/${courseId}/progress`).then(setP).catch(() => {}); }, [courseId]);
  if (!p || !p.total) return null;
  const claim = () => call(`/institute/courses/${courseId}/certificate`, 'POST').then((r) => nav(`/certificate/${r.cert_id}`)).catch((e) => toast.error(e.message));
  return (
    <div className="mt-10 border border-white/20 p-5" data-testid="wsti-progress">
      <div className="flex flex-wrap items-center gap-4 justify-between">
        <div>
          <p className="text-[10px] uppercase tracking-[0.3em] text-zinc-400">Your progress</p>
          <p className="font-mono text-lg mt-1" data-testid="wsti-progress-count">{p.passed} of {p.total} lesson quizzes passed</p>
          <p className="text-xs text-zinc-500 mt-1">Score {p.pass_mark}% or better on every lesson quiz to earn your WSTI Certificate of Completion.</p>
        </div>
        {p.cert_id || p.eligible
          ? <button type="button" onClick={p.cert_id ? () => nav(`/certificate/${p.cert_id}`) : claim} className="bg-white text-black h-11 px-6 text-[11px] uppercase tracking-[0.25em] font-semibold flex items-center gap-2" data-testid="wsti-certificate-btn"><Award className="w-4 h-4" />{p.cert_id ? 'View certificate' : 'Claim certificate'}</button>
          : <span className="text-xs text-zinc-500" data-testid="wsti-certificate-locked">Certificate unlocks when every quiz is passed</span>}
      </div>
      <div className="h-1 bg-white/10 mt-4"><div className="h-1 bg-white transition-[width] duration-700" style={{ width: `${(100 * p.passed) / p.total}%` }} /></div>
      <div className="flex flex-wrap gap-2 mt-3">{p.lessons.map((l) => <span key={l.lesson_id} className={`text-[10px] font-mono px-2 py-0.5 border ${l.passed ? 'border-white text-white' : 'border-white/15 text-zinc-500'}`} title={l.title} data-testid={`wsti-progress-${l.lesson_id}`}>{l.passed && <Check className="inline w-2.5 h-2.5 mr-1" />}{l.lesson_id}</span>)}</div>
    </div>
  );
};
