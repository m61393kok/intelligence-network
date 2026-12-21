import React, { useEffect, useState } from 'react';
import { PartyPopper } from 'lucide-react';
import { SocialLinks } from './SocialLinks';

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

export const MilestoneBanner = () => {
  const [m, setM] = useState(null);
  useEffect(() => { fetch(`${API}/public/social/followers`).then((r) => r.json()).then((d) => setM(d.milestone)).catch(() => {}); }, []);
  if (!m) return null;
  return (
    <div className="relative z-20 bg-white text-black px-6 py-3 flex flex-wrap items-center justify-center gap-4" data-testid="milestone-banner">
      <PartyPopper className="w-4 h-4" />
      <p className="text-sm font-semibold tracking-wide" data-testid="milestone-text">Thank you — Wall Street Terminal just passed {m.value.toLocaleString()} followers.</p>
      <div className="invert"><SocialLinks /></div>
    </div>
  );
};
