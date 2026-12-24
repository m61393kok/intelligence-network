import React, { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { toast } from 'sonner';
import { MessageSquare } from 'lucide-react';
import { Shell } from '../components/svc/Shell';

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;
const enc = encodeURIComponent;
const btn = 'h-9 px-4 border border-white/30 text-[11px] uppercase tracking-[0.2em] hover:bg-white hover:text-black transition-colors flex items-center';

export default function LiveQuestion() {
  const { msgId } = useParams();
  const [q, setQ] = useState(null);
  const [err, setErr] = useState('');
  useEffect(() => { fetch(`${API}/public/live/questions/${msgId}`).then((r) => (r.ok ? r.json() : Promise.reject(new Error('This question is not available')))).then(setQ).catch((e) => setErr(e.message)); }, [msgId]);
  const url = window.location.href;
  const title = q ? `${q.name} asked Alex & Sophie: "${q.text}"` : '';
  return (
    <Shell testid="live-question-page">
      <Link to="/live" className="text-[10px] uppercase tracking-[0.3em] text-zinc-500 hover:text-white" data-testid="live-question-back">← WST Live</Link>
      {err && <p className="text-zinc-400 mt-10" data-testid="live-question-error">{err}</p>}
      {q && (
        <div className="grid lg:grid-cols-[1fr_20rem] gap-10 mt-8">
          <div>
            <p className="text-[10px] uppercase tracking-[0.3em] text-zinc-400 flex items-center gap-2"><MessageSquare className="w-3.5 h-3.5" />Answered on air · from the live chat</p>
            <h1 className="text-3xl sm:text-4xl lg:text-5xl font-bold tracking-tight mt-4 leading-tight" data-testid="live-question-text">“{q.text}”</h1>
            <p className="text-zinc-400 mt-4">— {q.name}, WST Live viewer</p>
            {q.answer_excerpt && (
              <div className="mt-10 border-l-2 border-white pl-5 space-y-2 text-zinc-200" data-testid="live-question-answer">
                {q.answer_excerpt.split('\n').map((ln) => { const [who, ...rest] = ln.split(':'); return <p key={ln}>{rest.length ? <><span className="font-semibold text-white">{who}:</span>{rest.join(':')}</> : ln}</p>; })}
              </div>
            )}
            <div className="mt-10">
              <p className="text-[10px] uppercase tracking-[0.3em] text-zinc-500 mb-2">Full episode</p>
              <Link to={`/episode/${q.episode.episode_id}`} className="text-lg font-semibold hover:underline" data-testid="live-question-episode">{q.episode.title}</Link>
              <audio controls preload="metadata" className="w-full mt-4" src={`${API}/media/episodes/${q.episode.episode_id}.mp3`} data-testid="live-question-audio" />
            </div>
            <div className="flex flex-wrap gap-2 mt-8" data-testid="live-question-share">
              <a className={btn} target="_blank" rel="noreferrer" href={`https://x.com/intent/post?text=${enc(title)}&url=${enc(url)}&via=WallSteetTermin`} data-testid="live-question-share-x">Share on X</a>
              <a className={btn} target="_blank" rel="noreferrer" href={`https://www.linkedin.com/sharing/share-offsite/?url=${enc(url)}`} data-testid="live-question-share-linkedin">LinkedIn</a>
              <button type="button" className={btn} onClick={() => navigator.clipboard.writeText(url).then(() => toast.success('Link copied'))} data-testid="live-question-copy">Copy link</button>
            </div>
          </div>
          {q.episode.has_clip && (
            <div>
              <p className="text-[10px] uppercase tracking-[0.3em] text-zinc-500 mb-2">Episode clip</p>
              <video controls playsInline preload="metadata" className="w-full aspect-[9/16] bg-zinc-950 border border-white/15" src={`${API}/public/clips/${q.episode.episode_id}.mp4`} data-testid="live-question-clip" />
            </div>
          )}
        </div>
      )}
    </Shell>
  );
}
