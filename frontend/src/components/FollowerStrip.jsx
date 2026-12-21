import React, { useEffect, useState } from 'react';
import { SocialLinks } from './SocialLinks';

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

export const FollowerStrip = () => {
  const [d, setD] = useState(null);
  useEffect(() => { fetch(`${API}/public/social/followers`).then((r) => r.json()).then(setD).catch(() => {}); }, []);
  if (!d?.total) return null;
  const parts = [['YouTube', d.youtube], ['X', d.x], ['Instagram', d.instagram]].filter(([, n]) => n > 0);
  return (
    <section className="py-14 px-6 lg:px-12 bg-black border-t border-white/10" data-testid="follower-strip">
      <div className="max-w-6xl mx-auto flex flex-col md:flex-row md:items-end justify-between gap-6">
        <div>
          <p className="font-mono text-[10px] uppercase tracking-[0.35em] text-zinc-500">Our community</p>
          <p className="font-display text-4xl sm:text-5xl text-white mt-3" data-testid="follower-total">{d.total.toLocaleString()}</p>
          <p className="text-zinc-400 text-sm mt-2">followers across {parts.map(([k, n]) => `${k} ${n.toLocaleString()}`).join(' · ')}</p>
        </div>
        <SocialLinks />
      </div>
    </section>
  );
};
