import React, { useEffect, useState } from 'react';
import { Timer } from 'lucide-react';

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

const useFoundingOffer = () => {
  const [offer, setOffer] = useState(null);
  const [now, setNow] = useState(Date.now());
  useEffect(() => {
    fetch(`${API}/payments/founding-offer`).then((r) => r.json()).then(setOffer).catch(() => {});
    const t = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(t);
  }, []);
  if (!offer?.active || !offer.ends_at) return null;
  const left = Math.max(0, new Date(offer.ends_at).getTime() - now);
  if (!left) return null;
  return {
    ...offer,
    parts: [
      ['d', Math.floor(left / 864e5)],
      ['h', Math.floor((left / 36e5) % 24)],
      ['m', Math.floor((left / 6e4) % 60)],
      ['s', Math.floor((left / 1e3) % 60)],
    ],
  };
};

export { useFoundingOffer };

export const FoundingCountdown = ({ compact = false, onClaim }) => {
  const offer = useFoundingOffer();
  if (!offer) return null;
  return (
    <div
      data-testid="founding-countdown"
      className={`flex flex-wrap items-center gap-x-6 gap-y-3 ${compact ? 'justify-center text-xs py-2' : 'border border-white p-5'}`}
    >
      <div className="flex items-center gap-2 text-white">
        <Timer className="w-4 h-4" />
        <span className={`uppercase tracking-[0.25em] ${compact ? 'text-[10px]' : 'text-xs'}`}>Founding Member Offer</span>
        <span className="text-zinc-400 normal-case tracking-normal">· First month free</span>
      </div>
      <div className="flex items-center gap-2 font-mono text-white" data-testid="founding-countdown-timer">
        {offer.parts.map(([unit, val]) => (
          <span key={unit} className={`border border-white/30 ${compact ? 'px-1.5 py-0.5' : 'px-2.5 py-1 text-lg'}`}>
            {String(val).padStart(2, '0')}<span className="text-zinc-500 text-[10px] ml-0.5">{unit}</span>
          </span>
        ))}
      </div>
      {onClaim && (
        <button
          data-testid="founding-claim-btn"
          onClick={onClaim}
          className="text-[10px] uppercase tracking-[0.25em] bg-white text-black px-3 py-1.5 hover:bg-zinc-200 transition-colors"
        >
          Claim it
        </button>
      )}
    </div>
  );
};
