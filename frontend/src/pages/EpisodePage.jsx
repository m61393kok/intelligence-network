import { ServicesNav } from '../components/ServicesNav';
import React, { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { motion } from 'framer-motion';
import { toast } from 'sonner';
import { Link2, Mic, Clock, ArrowRight, MessageSquare, Download, ImageDown } from 'lucide-react';

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;
const FACADE = 'https://static.prod-images.emergentagent.com/jobs/124faf84-b842-4f7b-95ca-fb3a3b8d2989/images/1824e191b7a658d37b966f085be5fc8a2b84c4f60b061ca318938cbcc632adc1.jpeg';
const KIND = { briefing: 'Market Open Briefing', weekly_wrap: 'Weekly Wrap', showcase: 'Showcase' };
const mins = (s) => (s ? `${Math.max(1, Math.round(s / 60))} min` : '');
const day = (iso) => (iso ? new Date(iso).toLocaleDateString('en-US', { weekday: 'long', month: 'long', day: 'numeric', year: 'numeric' }) : '');

const shareInstagram = async (title, url) => {
  if (navigator.share) {
    try { await navigator.share({ title, text: `${title} — via @wallstreetterminal`, url }); return; } catch (e) { if (e.name === 'AbortError') return; }
  }
  await navigator.clipboard?.writeText(url);
  toast.success('Link copied — paste it into your Instagram story or bio', { description: 'Tag @wallstreetterminal so we can reshare it.' });
  window.open('https://www.instagram.com/', '_blank', 'noopener');
};

const shareStory = async (title, id) => {
  try {
    const blob = await (await fetch(`${API}/public/episodes/${id}/story.png?track=true`)).blob();
    const file = new File([blob], `wst-story-${id.slice(0, 8)}.png`, { type: 'image/png' });
    if (navigator.canShare?.({ files: [file] })) { await navigator.share({ files: [file], title }); return; }
    const a = Object.assign(document.createElement('a'), { href: URL.createObjectURL(blob), download: file.name });
    a.click();
    URL.revokeObjectURL(a.href);
    toast.success('Story card downloaded', { description: 'Open Instagram, add it to your story and tag @wallstreetterminal.' });
  } catch (e) { if (e.name !== 'AbortError') toast.error('Could not make the story card'); }
};

const ShareBar = ({ title, id }) => {
  const url = `${API}/share/episode/${id}`;
  const enc = encodeURIComponent;
  const btn = 'inline-flex items-center gap-2 border border-white/30 px-3 py-2 text-[11px] uppercase tracking-[0.2em] text-white hover:bg-white hover:text-black transition-colors';
  return (
    <div className="flex flex-wrap gap-2" data-testid="episode-share-bar">
      <button className={btn} data-testid="episode-copy-link" onClick={() => { navigator.clipboard?.writeText(url); toast.success('Link copied'); }}><Link2 className="w-3.5 h-3.5" /> Copy link</button>
      <a className={btn} data-testid="episode-share-x" target="_blank" rel="noreferrer" href={`https://x.com/intent/post?text=${enc(title)}&url=${enc(url)}&via=WallSteetTermin`}>Share on X</a>
      <a className={btn} data-testid="episode-share-linkedin" target="_blank" rel="noreferrer" href={`https://www.linkedin.com/sharing/share-offsite/?url=${enc(url)}`}>Share on LinkedIn</a>
      <button className={btn} data-testid="episode-share-instagram" onClick={() => shareInstagram(title, url)}>Share to Instagram</button>
      <button className={btn} data-testid="episode-story-card" onClick={() => shareStory(title, id)}><ImageDown className="w-3.5 h-3.5" /> Instagram story card</button>
      <a className={btn} data-testid="episode-share-linkedin" target="_blank" rel="noreferrer" href={`https://www.linkedin.com/sharing/share-offsite/?url=${enc(url)}`}>LinkedIn</a>
      <a className={btn} data-testid="episode-share-facebook" target="_blank" rel="noreferrer" href={`https://www.facebook.com/sharer/sharer.php?u=${enc(url)}`}>Facebook</a>
    </div>
  );
};

const MoreEpisodes = ({ currentId }) => {
  const [items, setItems] = useState([]);
  useEffect(() => { fetch(`${API}/public/episodes?limit=7`).then((r) => r.json()).then((d) => setItems(d.episodes || [])).catch(() => {}); }, []);
  const list = items.filter((e) => e.episode_id !== currentId).slice(0, 6);
  if (!list.length) return null;
  return (
    <section className="mt-20" data-testid="more-episodes">
      <div className="flex items-center justify-between mb-4">
        <p className="text-[10px] uppercase tracking-[0.35em] text-zinc-500">More from the network</p>
        <Link to="/episodes" data-testid="episode-archive-link" className="text-[10px] uppercase tracking-[0.25em] text-white underline underline-offset-4">All episodes</Link>
      </div>
      <div className="divide-y divide-white/10 border-y border-white/10">
        {list.map((e) => (
          <Link key={e.episode_id} to={`/episode/${e.episode_id}`} data-testid={`more-episode-${e.episode_id}`} className="flex items-center gap-4 py-4 group">
            <span className="text-[10px] uppercase tracking-[0.25em] text-zinc-500 w-32 shrink-0 hidden sm:block">{KIND[e.kind]}</span>
            <span className="flex-1 text-white group-hover:underline underline-offset-4 min-w-0">{e.title}</span>
            <span className="font-mono text-xs text-zinc-500 shrink-0">{mins(e.duration_seconds)}</span>
          </Link>
        ))}
      </div>
    </section>
  );
};

export default function EpisodePage() {
  const { episodeId } = useParams();
  const [ep, setEp] = useState(undefined);
  useEffect(() => {
    setEp(undefined);
    window.scrollTo(0, 0);
    fetch(`${API}/public/episodes/${episodeId}`).then((r) => (r.ok ? r.json() : null)).then(setEp).catch(() => setEp(null));
  }, [episodeId]);
  useEffect(() => { if (ep?.title) document.title = `${ep.title} | WALL STREET TERMINAL`; }, [ep]);

  return (
    <div className="min-h-screen bg-black text-white relative overflow-hidden" data-testid="episode-page">
      <div className="absolute inset-x-0 top-0 h-[520px] opacity-30" style={{ backgroundImage: `url(${FACADE})`, backgroundSize: 'cover', backgroundPosition: 'center 35%', filter: 'grayscale(100%)' }} />
      <div className="absolute inset-x-0 top-0 h-[520px] bg-gradient-to-b from-black/40 via-black/80 to-black" />
      <header className="relative z-20 max-w-5xl mx-auto px-6 py-6 flex items-center justify-between">
        <Link to="/" className="font-mono text-[11px] uppercase tracking-[0.35em]" data-testid="episode-home-link">Wall Street Terminal</Link>
        <ServicesNav />
        <Link to="/" className="text-[11px] uppercase tracking-[0.25em] bg-white text-black px-4 py-2 hover:bg-zinc-200 transition-colors" data-testid="episode-cta-top">Get full access</Link>
      </header>
      <main className="relative z-10 max-w-5xl mx-auto px-6 pt-16 pb-24">
        {ep === undefined && <p className="text-zinc-500" data-testid="episode-loading">Loading episode…</p>}
        {ep === null && (
          <div data-testid="episode-not-found">
            <h1 className="text-4xl font-bold">Episode not found</h1>
            <Link to="/" className="inline-block mt-6 underline underline-offset-4">Back to the homepage</Link>
          </div>
        )}
        {ep && (
          <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.6 }}>
            <p className="text-[10px] uppercase tracking-[0.35em] text-zinc-400 flex flex-wrap items-center gap-3">
              <span className="flex items-center gap-2"><Mic className="w-3.5 h-3.5" />{KIND[ep.kind]}</span>
              <span>·</span><span>{day(ep.feed_published_at)}</span>
              {ep.duration_seconds && <><span>·</span><span className="flex items-center gap-1"><Clock className="w-3 h-3" />{mins(ep.duration_seconds)}</span></>}
            </p>
            <h1 className="text-4xl sm:text-5xl lg:text-6xl font-bold tracking-tight mt-4 max-w-4xl leading-[1.05]" data-testid="episode-title">{ep.title}</h1>
            {ep.summary && <p className="text-zinc-300 text-base md:text-lg mt-6 max-w-2xl" data-testid="episode-summary">{ep.summary}</p>}
            <div className="mt-10 grid lg:grid-cols-[1fr_auto] gap-10 items-start">
              <div className="space-y-6 min-w-0">
                <div className="border border-white/20 bg-black/60 backdrop-blur p-5 flex gap-5 items-center">
                  <img src={`${API}/podcast/cover.jpg`} alt="Wall Street Terminal AI Podcast artwork" className="w-20 h-20 sm:w-24 sm:h-24 shrink-0 border border-white/10" data-testid="episode-artwork" />
                  <div className="flex-1 min-w-0">
                  <p className="text-[10px] uppercase tracking-[0.3em] text-zinc-500 mb-3">Hosted by Alex Mercer & Sophie Kade</p>
                  <audio controls preload="metadata" className="w-full" data-testid="episode-audio" src={`${API}/media/episodes/${ep.episode_id}.mp3`} />
                  </div>
                </div>
                <ShareBar title={ep.title} id={ep.episode_id} />
                {ep.listener_questions?.length > 0 && (
                  <div className="border border-white/10 p-5" data-testid="episode-listener-questions">
                    <p className="text-[10px] uppercase tracking-[0.3em] text-zinc-500 mb-3 flex items-center gap-2"><MessageSquare className="w-3.5 h-3.5" /> Listener questions answered</p>
                    {ep.listener_questions.map((q) => <p key={q.question} className="text-sm text-zinc-200 py-1.5"><span className="text-white font-semibold">{q.first_name}:</span> {q.question}</p>)}
                  </div>
                )}
                <div className="border border-white bg-white text-black p-6 flex flex-col sm:flex-row sm:items-center justify-between gap-4" data-testid="episode-member-cta">
                  <div>
                    <p className="font-bold text-lg">Get every briefing before the bell.</p>
                    <p className="text-sm text-zinc-600">Members unlock the Premium Vault, price alerts, earnings previews and listener questions.</p>
                  </div>
                  <Link to="/" className="inline-flex items-center gap-2 bg-black text-white px-5 py-3 text-xs uppercase tracking-[0.2em] hover:bg-zinc-800 shrink-0" data-testid="episode-cta-bottom">Join <ArrowRight className="w-4 h-4" /></Link>
                </div>
              </div>
              {ep.has_clip && (
                <div className="w-full max-w-[280px] mx-auto lg:mx-0">
                  <video data-testid="episode-clip" controls playsInline preload="metadata" className="w-full aspect-[9/16] bg-zinc-900 border border-white/10" src={`${API}/public/clips/${ep.episode_id}.mp4`} />
                  <div className="flex flex-wrap gap-2 mt-3">
                    <a href={`${API}/public/clips/${ep.episode_id}.mp4?download=true`} data-testid="episode-clip-download" className="inline-flex items-center gap-2 border border-white/30 px-3 py-2 text-[11px] uppercase tracking-[0.2em] hover:bg-white hover:text-black transition-colors"><Download className="w-3.5 h-3.5" />Download clip</a>
                    {ep.clip_shorts_url && <a href={ep.clip_shorts_url} target="_blank" rel="noreferrer" data-testid="episode-clip-shorts" className="inline-flex items-center gap-2 border border-white/30 px-3 py-2 text-[11px] uppercase tracking-[0.2em] hover:bg-white hover:text-black transition-colors">YouTube Short</a>}
                  </div>
                </div>
              )}
            </div>
          </motion.div>
        )}
        <MoreEpisodes currentId={episodeId} />
      </main>
    </div>
  );
}
