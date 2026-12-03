import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import { ArrowRight, Clock } from 'lucide-react';

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;
export const KIND_LABEL = { briefing: 'Market Open Briefing', weekly_wrap: 'Weekly Wrap', showcase: 'Showcase' };
export const epMins = (s) => (s ? `${Math.max(1, Math.round(s / 60))} min` : '');
export const epDate = (iso) => (iso ? new Date(iso).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' }) : '');

export const EpisodeCard = ({ e, i = 0 }) => (
  <motion.div initial={{ opacity: 0, y: 16 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true }} transition={{ delay: i * 0.06 }}>
    <Link to={`/episode/${e.episode_id}`} data-testid={`episode-card-${e.episode_id}`}
      className="group flex flex-col h-full border border-white/10 p-5 hover:border-white/40 hover:bg-white/[0.03] transition-colors">
      <div className="flex items-center justify-between text-[10px] uppercase tracking-[0.25em] text-zinc-500">
        <span className={e.kind === 'weekly_wrap' ? 'text-white' : ''}>{e.slot === 'briefing-0900' ? 'Pre-Bell Update' : KIND_LABEL[e.kind]}</span>
        <span className="font-mono normal-case tracking-normal flex items-center gap-1"><Clock className="w-3 h-3" />{epMins(e.duration_seconds)}</span>
      </div>
      <p className="text-white font-semibold leading-snug mt-3 group-hover:underline underline-offset-4">{e.title}</p>
      {e.summary && <p className="text-zinc-400 text-sm mt-2 line-clamp-2">{e.summary}</p>}
      <p className="mt-auto pt-4 text-[11px] font-mono text-zinc-500">{epDate(e.feed_published_at)}</p>
    </Link>
  </motion.div>
);

export const LatestEpisodes = () => {
  const [data, setData] = useState({ episodes: [], total: 0 });
  useEffect(() => { fetch(`${API}/public/episodes?limit=6`).then((r) => r.json()).then(setData).catch(() => {}); }, []);
  if (!data.episodes.length) return null;
  return (
    <div className="mt-16" data-testid="latest-episodes">
      <div className="flex items-end justify-between gap-4 mb-6">
        <div>
          <p className="text-[10px] uppercase tracking-[0.4em] text-zinc-500 mb-2">Latest episodes</p>
          <h3 className="text-2xl sm:text-3xl font-bold text-white tracking-tight">Press play on the market.</h3>
        </div>
        <Link to="/episodes" data-testid="all-episodes-link" className="inline-flex items-center gap-2 text-[11px] uppercase tracking-[0.25em] text-white border border-white/30 px-4 py-2 hover:bg-white hover:text-black transition-colors shrink-0">
          All {data.total} <ArrowRight className="w-3.5 h-3.5" />
        </Link>
      </div>
      <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">{data.episodes.map((e, i) => <EpisodeCard key={e.episode_id} e={e} i={i} />)}</div>
    </div>
  );
};
