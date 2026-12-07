import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { toast } from 'sonner';
import { Cpu, Loader2, Lock } from 'lucide-react';
import { Button } from '../ui/button';

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;
const opts = { credentials: 'include' };

const Story = ({ s, i }) => (
  <li className="py-3 border-b border-white/5" data-testid={`ai-digest-story-${i}`}>
    <p className="text-sm text-white leading-snug"><span className="font-mono text-zinc-500 mr-2">{i + 1}</span>{s.headline}</p>
    <p className="text-xs text-zinc-400 mt-1">{s.why}</p>
    <p className="text-[10px] font-mono uppercase tracking-wider text-zinc-500 mt-1">{s.source}{s.tickers?.length ? ` · ${s.tickers.join(' · ')}` : ''}</p>
  </li>
);

export const AIDigestCard = ({ isAdmin }) => {
  const [data, setData] = useState(null);
  const load = useCallback(() => fetch(`${API}/ai-digest/latest`, opts).then((r) => r.json()).then(setData).catch(() => setData({})), []);
  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    if (!data?.recording) return undefined;
    const t = setInterval(load, 10000);
    return () => clearInterval(t);
  }, [data?.recording, load]);
  const record = async () => {
    const r = await fetch(`${API}/ai-digest/run`, { ...opts, method: 'POST' });
    if (r.ok) { toast.success('Writing today’s AI on Wall Street…'); load(); } else toast.error((await r.json()).detail || 'Could not start');
  };
  if (!data) return null;
  const d = data.digest;
  return (
    <div className="border border-white/20 p-5 min-w-0" data-testid="ai-digest-card">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-[10px] uppercase tracking-[0.35em] text-zinc-500 flex items-center gap-2"><Cpu className="w-3.5 h-3.5" /> AI on Wall Street · daily 7:30 AM ET · members</p>
          <h3 className="text-white font-bold mt-1 leading-snug" data-testid="ai-digest-title">{d ? d.title : 'The first AI on Wall Street digest arrives tomorrow at 7:30 AM ET.'}</h3>
          {d?.summary && <p className="text-sm text-zinc-400 mt-1">{d.summary}</p>}
          {data.recording && <p className="text-xs text-zinc-400 mt-1 flex items-center gap-2" data-testid="ai-digest-recording"><Loader2 className="w-3 h-3 animate-spin" /> Writing today’s digest…</p>}
        </div>
        {isAdmin && <Button data-testid="ai-digest-record-btn" onClick={record} disabled={data.recording} variant="outline" className="rounded-none border-white/30 bg-transparent text-white hover:bg-white hover:text-black text-xs">Write now</Button>}
      </div>
      {d && data.locked && (
        <div className="mt-4 flex flex-wrap items-center gap-3 border-t border-white/10 pt-4" data-testid="ai-digest-locked">
          <Lock className="w-4 h-4" /><p className="text-sm text-zinc-300 flex-1">The five stories, market angle and audio are for Insider and Inner Circle members.</p>
          <Link to="/membership" className="bg-white text-black px-4 py-2 text-[11px] uppercase tracking-[0.2em] hover:bg-zinc-200" data-testid="ai-digest-upgrade">Unlock</Link>
        </div>
      )}
      {d && !data.locked && (
        <div className="mt-4 grid lg:grid-cols-[1fr_22rem] gap-6">
          <ol data-testid="ai-digest-stories">{(d.stories || []).map((s, i) => <Story key={i} s={s} i={i} />)}</ol>
          <div className="space-y-3">
            {d.takeaway && <p className="text-sm text-white border-l-2 border-white pl-3" data-testid="ai-digest-takeaway">{d.takeaway}</p>}
            {d.audio_status === 'ready' && <audio data-testid="ai-digest-audio" controls preload="none" className="w-full" src={`${API}/media/episodes/${d.episode_id}.mp3`} />}
          </div>
        </div>
      )}
    </div>
  );
};
