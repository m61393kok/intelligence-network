import { ServicesNav } from '../components/ServicesNav';
import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { toast } from 'sonner';
import { motion } from 'framer-motion';
import { ExternalLink, Heart, Loader2, Star } from 'lucide-react';
import { useAuth } from '../App';
import { call, money } from '../components/match/api';

const CompanyCard = ({ c, i, following, onFollow, own }) => (
  <motion.div initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: (i % 12) * 0.04 }}
    className={`relative border p-6 flex flex-col transition-colors ${c.spotlight ? 'border-white bg-zinc-950' : 'border-white/15 hover:border-white/50'}`} data-testid={`showcase-card-${c.profile_id}`}>
    {c.spotlight && <span className="absolute -top-3 left-6 bg-white text-black text-[10px] uppercase tracking-[0.3em] px-2 py-0.5 flex items-center gap-1" data-testid={`showcase-spotlight-${c.profile_id}`}><Star className="w-3 h-3 fill-black" />Spotlight</span>}
    <p className="text-[10px] uppercase tracking-[0.3em] text-zinc-500">{c.sectors.join(' · ')}</p>
    <h3 className="text-xl font-bold mt-2">{c.name}</h3>
    <p className="text-zinc-300 text-sm mt-1">{c.headline}</p>
    <p className="text-zinc-500 text-sm mt-4 leading-relaxed flex-1 line-clamp-5">{c.about}</p>
    <div className="mt-5 flex items-center gap-4 font-mono text-xs text-zinc-400">
      <span>{c.stage}</span><span>{c.region}</span>{c.amount_max ? <span>Raising {money(c.amount_max)}</span> : null}
    </div>
    <div className="mt-5 flex items-center gap-3">
      {own ? <span className="h-10 px-4 text-[11px] uppercase tracking-[0.2em] border border-white/20 text-zinc-400 flex items-center gap-2" data-testid={`showcase-own-${c.profile_id}`}><Heart className="w-3.5 h-3.5" />Your company · {c.interest}</span> : <button onClick={() => onFollow(c)} data-testid={`showcase-follow-${c.profile_id}`}
        className={`h-10 px-4 text-[11px] uppercase tracking-[0.2em] flex items-center gap-2 transition-colors ${following ? 'bg-white text-black' : 'border border-white/40 hover:bg-white hover:text-black'}`}>
        <Heart className={`w-3.5 h-3.5 ${following ? 'fill-black' : ''}`} />{following ? 'Following' : 'Follow'} · <span data-testid={`showcase-interest-${c.profile_id}`}>{c.interest}</span>
      </button>}
      {c.website && <a href={c.website} target="_blank" rel="noopener noreferrer nofollow" className="text-zinc-400 hover:text-white" data-testid={`showcase-website-${c.profile_id}`}><ExternalLink className="w-4 h-4" /></a>}
    </div>
  </motion.div>
);

export default function Showcase() {
  const { user, login } = useAuth();
  const [data, setData] = useState(null);
  const [sector, setSector] = useState('');
  const [mine, setMine] = useState([]);
  const [ownId, setOwnId] = useState(null);

  useEffect(() => { document.title = 'Showcase | WALL STREET TERMINAL'; }, []);
  useEffect(() => { call(`/public/showcase${sector ? `?sector=${encodeURIComponent(sector)}` : ''}`).then(setData).catch(() => setData({ companies: [], sectors: [] })); }, [sector]);
  useEffect(() => {
    if (!user) return;
    call('/showcase/mine').then((d) => setMine(d.profile_ids)).catch(() => {});
    call('/match/me').then((d) => setOwnId(d.profile?.profile_id || null)).catch(() => {});
  }, [user]);

  const follow = async (c) => {
    if (!user) { toast('Sign in to follow companies'); login(); return; }
    try {
      const r = await call(`/showcase/${c.profile_id}/interest`, 'POST');
      setMine((m) => (r.interested ? [...m, c.profile_id] : m.filter((x) => x !== c.profile_id)));
      setData((d) => ({ ...d, companies: d.companies.map((x) => (x.profile_id === c.profile_id ? { ...x, interest: r.interest } : x)) }));
    } catch (e) { toast.error(e.message); }
  };

  return (
    <div className="min-h-screen bg-black text-white" data-testid="showcase-page">
      <header className="relative z-20 max-w-6xl mx-auto px-6 py-6 flex gap-4 items-center justify-between">
        <Link to="/" className="font-mono text-[11px] uppercase tracking-[0.35em]" data-testid="showcase-home-link">Wall Street Terminal</Link>
        <ServicesNav />
        <Link to={user ? '/match' : '/membership'} onClick={(e) => { if (!user) { e.preventDefault(); login(); } }} data-testid="showcase-join-link"
          className="text-[11px] uppercase tracking-[0.25em] bg-white text-black px-4 py-2 hover:bg-zinc-200 transition-colors">List your company</Link>
      </header>
      <main className="max-w-6xl mx-auto px-6 pt-12 pb-24">
        <p className="text-[10px] uppercase tracking-[0.4em] text-zinc-500">The Showcase</p>
        <h1 className="text-4xl sm:text-5xl lg:text-6xl font-bold tracking-tight mt-3">Companies pitching to our listeners.</h1>
        <p className="text-zinc-400 mt-4 max-w-2xl">Follow the businesses you want to hear more from. The most-followed get featured by Alex & Sophie. <Link to="/episodes?kind=showcase" className="underline" data-testid="showcase-episodes-link">Hear past Showcase episodes</Link>.</p>
        <div className="flex flex-wrap gap-2 mt-8" data-testid="showcase-filters">
          {['', ...(data?.sectors || [])].map((s) => (
            <button key={s || 'all'} onClick={() => setSector(s)} data-testid={`showcase-filter-${s || 'all'}`}
              className={`px-3 py-1.5 text-[11px] uppercase tracking-[0.15em] border transition-colors ${sector === s ? 'bg-white text-black border-white' : 'border-white/25 text-zinc-300 hover:text-white'}`}>{s || 'All'}</button>
          ))}
        </div>
        {!data ? <Loader2 className="w-6 h-6 animate-spin mx-auto mt-10" /> : !data.companies.length
          ? <p className="text-zinc-500 mt-10" data-testid="showcase-empty">No companies listed here yet — be the first.</p>
          : <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4 mt-8">{data.companies.map((c, i) => <CompanyCard key={c.profile_id} c={c} i={i} following={mine.includes(c.profile_id)} onFollow={follow} own={c.profile_id === ownId} />)}</div>}
      </main>
    </div>
  );
}
