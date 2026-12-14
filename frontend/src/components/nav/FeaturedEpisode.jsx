import React, { useEffect, useRef, useState } from 'react';
import { Play, Pause, ArrowUpRight } from 'lucide-react';

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;
const KIND = { briefing: 'Market Briefing', weekly_wrap: 'Weekly Wrap', showcase: 'Showcase' };

export const FeaturedEpisode = ({ onOpen }) => {
  const [ep, setEp] = useState(null);
  const [playing, setPlaying] = useState(false);
  const audio = useRef(null);

  useEffect(() => {
    fetch(`${API}/public/episodes?limit=1`).then((r) => r.json()).then((d) => setEp(d.episodes?.[0] || null)).catch(() => {});
    return () => audio.current?.pause();
  }, []);

  if (!ep) return <div className="p-4 text-xs text-zinc-500" data-testid="featured-episode-empty">New episode coming soon</div>;

  const toggle = (e) => {
    e.stopPropagation();
    if (!audio.current) {
      audio.current = new Audio(`${API}/media/episodes/${ep.episode_id}.mp3`);
      audio.current.onended = () => setPlaying(false);
    }
    if (playing) { audio.current.pause(); setPlaying(false); } else { audio.current.play().then(() => setPlaying(true)).catch(() => setPlaying(false)); }
  };
  const mins = ep.duration_seconds ? `${Math.round(ep.duration_seconds / 60)} min` : '';

  return (
    <div className="p-4 border-l border-white/10 h-full flex flex-col" data-testid="featured-episode">
      <p className="font-mono text-[10px] uppercase tracking-[0.3em] text-zinc-500 mb-2">Latest episode</p>
      <p className="text-[11px] uppercase tracking-[0.2em] text-zinc-400">{KIND[ep.kind] || 'Episode'}{mins && ` · ${mins}`}</p>
      <p className="text-sm text-white mt-1 line-clamp-3" data-testid="featured-episode-title">{ep.title}</p>
      <div className="mt-auto pt-4 flex items-center gap-3">
        <button type="button" onClick={toggle} aria-label={playing ? 'Pause episode' : 'Play episode'}
          className="w-10 h-10 rounded-full bg-white text-black flex items-center justify-center hover:scale-105 transition-transform"
          data-testid="featured-episode-play">
          {playing ? <Pause size={16} /> : <Play size={16} className="ml-0.5" />}
        </button>
        <button type="button" onClick={() => onOpen(`/episode/${ep.episode_id}`)} className="text-xs text-zinc-300 hover:text-white flex items-center gap-1"
          data-testid="featured-episode-open">Open page <ArrowUpRight size={12} /></button>
      </div>
    </div>
  );
};
