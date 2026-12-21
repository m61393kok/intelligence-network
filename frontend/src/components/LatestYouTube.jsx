import React, { useEffect, useState } from 'react';
import { Youtube } from 'lucide-react';

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

export const LatestYouTube = () => {
  const [d, setD] = useState(null);
  useEffect(() => { fetch(`${API}/public/youtube/latest`).then((r) => r.json()).then(setD).catch(() => {}); }, []);
  const v = d?.videos?.[0];
  if (!v) return null;
  return (
    <section className="py-20 px-6 lg:px-12 bg-black border-t border-white/10" data-testid="latest-youtube">
      <div className="max-w-6xl mx-auto grid lg:grid-cols-[1fr_22rem] gap-10 items-center">
        <div className="aspect-video border border-white/15 bg-zinc-900">
          <iframe className="w-full h-full" src={`https://www.youtube-nocookie.com/embed/${v.video_id}`} title={v.title} loading="lazy"
            allow="accelerometer; clipboard-write; encrypted-media; gyroscope; picture-in-picture" allowFullScreen data-testid="latest-youtube-player" />
        </div>
        <div>
          <p className="font-mono text-[10px] uppercase tracking-[0.35em] text-zinc-500 flex items-center gap-2"><Youtube className="w-4 h-4" /> Latest on YouTube</p>
          <h2 className="font-display text-2xl text-white mt-4 leading-snug" data-testid="latest-youtube-title">{v.title}</h2>
          <p className="font-mono text-xs text-zinc-500 mt-3">{new Date(v.published).toLocaleDateString('en-US', { month: 'long', day: 'numeric', year: 'numeric' })}</p>
          <a href={d.channel_url} target="_blank" rel="noopener noreferrer" className="inline-block mt-8 bg-white text-black px-5 py-3 text-xs uppercase tracking-[0.2em] font-semibold hover:bg-zinc-200 transition-colors" data-testid="latest-youtube-subscribe">Subscribe on YouTube</a>
        </div>
      </div>
    </section>
  );
};
