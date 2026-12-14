import { ServicesNav } from '../components/ServicesNav';
import React, { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { Loader2 } from 'lucide-react';
import { EpisodeCard } from '../components/LatestEpisodes';

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;
const PAGE = 24;
const FILTERS = [['all', 'All'], ['briefing', 'Briefings'], ['weekly_wrap', 'Weekly Wraps'], ['showcase', 'Showcase']];

const EMPTY = {
  all: 'No episodes yet — the next briefing airs at 8:30 AM ET.',
  briefing: 'No briefings yet — the next one airs at 8:30 AM ET.',
  weekly_wrap: 'No Weekly Wraps yet — the next one airs Friday after the close.',
  showcase: 'No Showcase episodes yet — matched companies are featured here once approved.',
};

export default function EpisodesArchive() {
  const [params] = useSearchParams();
  const [kind, setKind] = useState(FILTERS.some(([k]) => k === params.get('kind')) ? params.get('kind') : 'all');
  const [items, setItems] = useState([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);

  const load = async (skip, reset) => {
    setLoading(true);
    const k = kind === 'all' ? '' : `&kind=${kind}`;
    try {
      const d = await (await fetch(`${API}/public/episodes?limit=${PAGE}&skip=${skip}${k}`)).json();
      setItems((prev) => (reset ? d.episodes : [...prev, ...d.episodes]));
      setTotal(d.total);
    } catch (e) { /* keep current list */ } finally { setLoading(false); }
  };
  useEffect(() => { document.title = 'Episodes | WALL STREET TERMINAL'; }, []);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => { load(0, true); }, [kind]);

  return (
    <div className="min-h-screen bg-black text-white" data-testid="episodes-archive">
      <header className="relative z-20 max-w-6xl mx-auto px-6 py-6 flex gap-4 items-center justify-between">
        <Link to="/" className="font-mono text-[11px] uppercase tracking-[0.35em]" data-testid="archive-home-link">Wall Street Terminal</Link>
        <ServicesNav />
        <Link to="/" className="text-[11px] uppercase tracking-[0.25em] bg-white text-black px-4 py-2 hover:bg-zinc-200 transition-colors">Get full access</Link>
      </header>
      <main className="max-w-6xl mx-auto px-6 pt-12 pb-24">
        <p className="text-[10px] uppercase tracking-[0.4em] text-zinc-500">The archive</p>
        <h1 className="text-4xl sm:text-5xl lg:text-6xl font-bold tracking-tight mt-3">Every briefing, Weekly Wrap and Showcase.</h1>
        <div className="flex flex-wrap gap-2 mt-8" data-testid="archive-filters">
          {FILTERS.map(([k, label]) => (
            <button key={k} onClick={() => setKind(k)} data-testid={`archive-filter-${k}`}
              className={`px-4 py-2 text-[11px] uppercase tracking-[0.2em] border transition-colors ${kind === k ? 'bg-white text-black border-white' : 'border-white/30 text-zinc-300 hover:text-white'}`}>{label}</button>
          ))}
          <span className="ml-auto self-center font-mono text-xs text-zinc-500" data-testid="archive-count">{total} {total === 1 ? 'episode' : 'episodes'}</span>
        </div>
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4 mt-8">{items.map((e, i) => <EpisodeCard key={e.episode_id} e={e} i={i % PAGE} />)}</div>
        {loading && <Loader2 className="w-6 h-6 animate-spin mx-auto mt-10 text-white" />}
        {!loading && !items.length && <p className="text-zinc-500 mt-10" data-testid="archive-empty">{EMPTY[kind]}</p>}
        {!loading && items.length < total && (
          <button onClick={() => load(items.length, false)} data-testid="archive-load-more"
            className="block mx-auto mt-10 border border-white/30 px-6 py-3 text-[11px] uppercase tracking-[0.25em] hover:bg-white hover:text-black transition-colors">Load more</button>
        )}
      </main>
    </div>
  );
}
