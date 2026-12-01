import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Card, CardContent, CardHeader, CardTitle } from '../ui/card';
import { Button } from '../ui/button';
import { Switch } from '../ui/switch';
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '../ui/dialog';
import { toast } from 'sonner';
import { Bell, CalendarDays, Loader2, Mic, Sparkles, ExternalLink, Download } from 'lucide-react';

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;
const opts = { credentials: 'include' };
const send = async (url, method, body) => {
  const res = await fetch(url, { ...opts, method, headers: { 'Content-Type': 'application/json' }, body: body ? JSON.stringify(body) : undefined });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || 'Request failed');
  return data;
};
const Title = ({ icon: Icon, children }) => (
  <CardTitle className="text-white uppercase tracking-[0.2em] text-xs flex items-center gap-2"><Icon className="w-4 h-4" />{children}</CardTitle>
);

export const ClipRow = ({ b, isAdmin, onMake }) => {
  if (b.clip_status === 'processing') return <p className="text-xs flex items-center gap-2" data-testid="clip-processing"><Loader2 className="w-3 h-3 animate-spin" /> Cutting the 30-second vertical clip…</p>;
  if (b.clip_status === 'ready') return (
    <div className="flex flex-wrap items-center gap-2" data-testid="clip-ready">
      <a href={`${API}/media/clips/${b.episode_id}.mp4`} data-testid="clip-download-btn"
        className="inline-flex items-center gap-2 border border-black px-3 py-2 text-[11px] uppercase tracking-[0.2em] hover:bg-black hover:text-white transition-colors">
        <Download className="w-3.5 h-3.5" /> 30s clip for TikTok & Shorts
      </a>
      {b.clip_shorts_url && <a href={b.clip_shorts_url} target="_blank" rel="noreferrer" data-testid="clip-shorts-link" className="text-[11px] underline underline-offset-4">Live on Shorts</a>}
    </div>
  );
  if (!isAdmin) return null;
  return (
    <button onClick={onMake} data-testid="clip-make-btn" className="text-[11px] uppercase tracking-[0.2em] underline underline-offset-4 text-left">
      {b.clip_status === 'failed' ? 'Clip failed — try again' : 'Make 30-second clip'}
    </button>
  );
};

export const BriefingCard = ({ isAdmin }) => {
  const [data, setData] = useState({ briefings: [], recording: false });
  const load = useCallback(() => fetch(`${API}/briefings?limit=1`, opts).then((r) => r.json()).then(setData).catch(() => {}), []);
  useEffect(() => { load(); }, [load]);
  const clipBusy = data.briefings[0]?.clip_status === 'processing';
  useEffect(() => {
    if (!data.recording && !clipBusy) return;
    const t = setInterval(load, 8000);
    return () => clearInterval(t);
  }, [data.recording, clipBusy, load]);
  const makeClip = async () => {
    try { await send(`${API}/briefings/${data.briefings[0].episode_id}/clip`, 'POST'); toast.success('Cutting a 30-second clip…'); load(); } catch (e) { toast.error(e.message); }
  };
  const record = async () => {
    try { await send(`${API}/briefings/run`, 'POST', { slot: 'briefing-0830' }); toast.success('Recording a fresh briefing…'); load(); } catch (e) { toast.error(e.message); }
  };
  const b = data.briefings[0];
  return (
    <div className="border border-white bg-white text-black p-5 sm:p-6 flex flex-col lg:flex-row lg:items-center gap-6 min-w-0" data-testid="briefing-card">
      <div className="flex-1 min-w-0">
        <p className="text-[10px] uppercase tracking-[0.35em] flex items-center gap-2"><Mic className="w-3.5 h-3.5" /> Market Open Briefing · weekdays 8:30 & 9:00 AM ET</p>
        {b ? (
          <>
            <h2 className="text-xl font-bold mt-2 leading-snug" data-testid="briefing-title">{b.title}</h2>
            {b.summary && <p className="text-sm text-zinc-600 mt-1">{b.summary}</p>}
          </>
        ) : <h2 className="text-xl font-bold mt-2">The first briefing lands before tomorrow's opening bell.</h2>}
        {data.recording && <p className="text-xs mt-2 flex items-center gap-2" data-testid="briefing-recording"><Loader2 className="w-3 h-3 animate-spin" /> Alex & Sophie are recording a new briefing…</p>}
      </div>
      <div className="flex flex-col gap-3 w-full lg:w-96">
        {b?.audio_status === 'ready' && <audio data-testid="briefing-audio" controls preload="none" className="w-full" src={`${API}/media/episodes/${b.episode_id}.mp3`} />}
        {b && <ClipRow b={b} isAdmin={isAdmin} onMake={makeClip} />}
        {b?.audio_status === 'ready' && <a href={`/episode/${b.episode_id}`} data-testid="briefing-share-link" className="text-[11px] uppercase tracking-[0.2em] underline underline-offset-4">Open shareable page</a>}
        {isAdmin && (
          <Button data-testid="briefing-record-btn" onClick={record} disabled={data.recording}
            className="rounded-none bg-black text-white hover:bg-zinc-800 uppercase tracking-[0.2em] text-xs">Record briefing now</Button>
        )}
      </div>
    </div>
  );
};

const PreviewDialog = ({ p, onClose }) => (
  <Dialog open={!!p} onOpenChange={(o) => !o && onClose()}>
    <DialogContent className="bg-black border-white/20 max-w-2xl max-h-[85vh] overflow-y-auto" data-testid="earnings-preview-dialog">
      <DialogHeader><DialogTitle className="text-white flex items-center gap-2"><CalendarDays className="w-4 h-4" /> Earnings preview</DialogTitle></DialogHeader>
      {p?.loading ? (
        <div className="py-12 text-center text-zinc-400 text-sm"><Loader2 className="w-6 h-6 animate-spin mx-auto mb-3 text-white" />Writing the preview…</div>
      ) : p && (
        <div className="space-y-5 text-sm" data-testid="earnings-preview-content">
          <div>
            <p className="text-[10px] uppercase tracking-[0.3em] text-zinc-500">{p.symbol} · reports {p.date} · EPS est {p.eps_estimate != null ? p.eps_estimate.toFixed(2) : '—'}</p>
            <h3 className="text-xl font-bold text-white mt-1">{p.headline}</h3>
          </div>
          <p className="text-zinc-200 leading-relaxed">{p.setup}</p>
          <section><p className="text-xs uppercase tracking-[0.2em] text-zinc-500 mb-1">What to watch</p>
            <ul className="space-y-1">{p.what_to_watch.map((w) => <li key={w} className="text-white border-l border-white/40 pl-3">{w}</li>)}</ul></section>
          <div className="grid sm:grid-cols-2 gap-3">
            <div className="border border-white/20 p-3"><p className="text-xs uppercase tracking-[0.2em] text-zinc-500 mb-1">Bull case</p><p className="text-zinc-200">{p.bull_case}</p></div>
            <div className="border border-white/20 p-3"><p className="text-xs uppercase tracking-[0.2em] text-zinc-500 mb-1">Bear case</p><p className="text-zinc-200">{p.bear_case}</p></div>
          </div>
          <p className="text-[10px] text-zinc-600">AI preview for information only — not investment advice.</p>
        </div>
      )}
    </DialogContent>
  </Dialog>
);

const RecapDialog = ({ r, onClose }) => (
  <Dialog open={!!r} onOpenChange={(o) => !o && onClose()}>
    <DialogContent className="bg-black border-white/20 max-w-2xl max-h-[85vh] overflow-y-auto" data-testid="earnings-recap-dialog">
      <DialogHeader><DialogTitle className="text-white flex items-center gap-2"><CalendarDays className="w-4 h-4" /> Earnings recap</DialogTitle></DialogHeader>
      {r?.loading ? (
        <div className="py-12 text-center text-zinc-400 text-sm"><Loader2 className="w-6 h-6 animate-spin mx-auto mb-3 text-white" />Reading the results…</div>
      ) : r && (
        <div className="space-y-5 text-sm" data-testid="earnings-recap-content">
          <div>
            <p className="text-[10px] uppercase tracking-[0.3em] text-zinc-500">{r.symbol} · reported {r.date}</p>
            <h3 className="text-xl font-bold text-white mt-1"><span className="bg-white text-black px-2 mr-2 text-sm uppercase" data-testid="recap-verdict">{r.verdict}</span>{r.headline}</h3>
          </div>
          <div className="grid grid-cols-2 gap-3 font-mono">
            <div className="border border-white/20 p-3"><p className="text-[10px] text-zinc-500 uppercase">EPS actual / est</p><p className="text-white text-lg">{r.eps_actual ?? '—'} / {r.eps_estimate ?? '—'}</p></div>
            <div className="border border-white/20 p-3"><p className="text-[10px] text-zinc-500 uppercase">Revenue actual / est</p><p className="text-white text-lg">{r.revenue_actual ? `$${(r.revenue_actual / 1e9).toFixed(2)}B` : '—'} / {r.revenue_estimate ? `$${(r.revenue_estimate / 1e9).toFixed(2)}B` : '—'}</p></div>
          </div>
          <p className="text-zinc-200 leading-relaxed">{r.summary}</p>
          <ul className="space-y-1">{r.highlights.map((h) => <li key={h} className="text-white border-l border-white/40 pl-3">{h}</li>)}</ul>
          <p className="border border-white/20 p-3 text-white"><strong>What's next:</strong> {r.what_next}</p>
          <p className="text-[10px] text-zinc-600">AI recap for information only — not investment advice.</p>
        </div>
      )}
    </DialogContent>
  </Dialog>
);

export const EarningsCard = ({ refreshKey }) => {
  const [preview, setPreview] = useState(null);
  const [recap, setRecap] = useState(null);
  const [recaps, setRecaps] = useState([]);
  const openRecap = async (symbol) => {
    setRecap({ loading: true });
    try { setRecap(await send(`${API}/markets/earnings/${encodeURIComponent(symbol)}/recap`, 'GET')); } catch (e) { setRecap(null); toast.error(e.message); }
  };
  const openPreview = async (symbol) => {
    setPreview({ loading: true });
    try { setPreview(await send(`${API}/markets/earnings/${encodeURIComponent(symbol)}/preview`, 'GET')); } catch (e) { setPreview(null); toast.error(e.message); }
  };
  const [items, setItems] = useState(null);
  useEffect(() => { fetch(`${API}/markets/earnings`, opts).then((r) => r.json()).then((d) => { setItems(d.items || []); setRecaps(d.recaps || []); }).catch(() => setItems([])); }, [refreshKey]);
  const hour = (h) => ({ bmo: 'Before open', amc: 'After close', dmh: 'During market' }[h] || 'Time TBD');
  return (
    <Card className="bg-card border-white/10" data-testid="earnings-card">
      <CardHeader className="pb-2"><Title icon={CalendarDays}>Earnings this week · watchlist</Title></CardHeader>
      <CardContent>
        {items === null ? <p className="text-xs text-zinc-500">Loading…</p> : items.length ? items.map((e) => (
          <div key={`${e.symbol}-${e.date}`} className="flex flex-wrap items-center gap-x-3 gap-y-1 py-2.5 border-b border-white/5 text-sm" data-testid={`earnings-row-${e.symbol}`}>
            <span className="font-mono font-semibold text-white w-16">{e.symbol}</span>
            <span className="text-zinc-300 flex-1 min-w-[160px]">{new Date(`${e.date}T12:00:00`).toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric' })} · {hour(e.hour)}</span>
            <span className="font-mono text-xs text-zinc-400">EPS est {e.epsEstimate != null ? e.epsEstimate.toFixed(2) : '—'}{e.epsActual != null && ` · act ${e.epsActual}`}</span>
            {e.epsActual == null
              ? <ExplainButton onClick={() => openPreview(e.symbol)} testId={`earnings-preview-btn-${e.symbol}`} label="Preview" />
              : <ExplainButton onClick={() => openRecap(e.symbol)} testId={`earnings-recap-btn-${e.symbol}`} label="Recap" />}
          </div>
        )) : <p className="text-sm text-zinc-400" data-testid="earnings-empty">None of your watchlist stocks report earnings this week.</p>}
        {recaps.length > 0 && (
          <div className="mt-4" data-testid="recent-recaps">
            <p className="text-[10px] uppercase tracking-[0.3em] text-zinc-500 mb-1">Latest recaps</p>
            {recaps.map((r) => (
              <button key={r.key} onClick={() => setRecap(r)} data-testid={`recap-item-${r.symbol}`} className="w-full text-left flex items-center gap-3 py-2 border-b border-white/5 text-sm hover:bg-white/[0.03]">
                <span className="font-mono font-semibold text-white w-14 shrink-0">{r.symbol}</span>
                <span className="text-[10px] uppercase border border-white/30 px-1.5 text-white shrink-0">{r.verdict}</span>
                <span className="text-zinc-300 truncate min-w-0">{r.headline}</span>
              </button>
            ))}
          </div>
        )}
      </CardContent>
      <PreviewDialog p={preview} onClose={() => setPreview(null)} />
      <RecapDialog r={recap} onClose={() => setRecap(null)} />
    </Card>
  );
};

const ALERT_ROWS = [
  { key: 'briefing_email', label: 'Morning briefing email — weekdays at 8:30 AM ET' },
  { key: 'enabled', label: 'Price alerts — watchlist stocks that moved 5%+, after the 4 PM close' },
  { key: 'earnings_email', label: 'Earnings previews the evening before, and recaps the morning after' },
];

export const AlertsPanel = () => {
  const [s, setS] = useState(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => { fetch(`${API}/alerts/settings`, opts).then((r) => r.json()).then(setS).catch(() => {}); }, []);
  if (!s) return null;
  const toggle = async (key, value) => {
    try { setS(await send(`${API}/alerts/settings`, 'PUT', { [key]: value })); toast.success(value ? 'Email turned on' : 'Email turned off'); } catch (e) { toast.error(e.message); }
  };
  const preview = async () => {
    setBusy(true);
    try { const d = await send(`${API}/alerts/preview`, 'POST'); toast.success(`Preview sent to ${d.to}`); } catch (e) { toast.error(e.message); } finally { setBusy(false); }
  };
  return (
    <div className="border border-white/10 p-4 text-sm space-y-3 mb-2" data-testid="alerts-panel">
      <div className="flex items-center gap-2 text-white text-xs uppercase tracking-[0.2em]"><Bell className="w-4 h-4" /> Email me <span className="text-zinc-500 normal-case tracking-normal">· {s.email}</span></div>
      {s.eligible ? (
        <>
          {ALERT_ROWS.map(({ key, label }) => (
            <label key={key} className="flex items-center justify-between gap-4 text-zinc-300 cursor-pointer">
              <span className="min-w-0">{label}</span>
              <Switch checked={!!s[key]} onCheckedChange={(v) => toggle(key, v)} data-testid={key === 'enabled' ? 'alerts-toggle' : `${key.replace('_', '-')}-toggle`} />
            </label>
          ))}
          <Button size="sm" variant="outline" onClick={preview} disabled={busy} data-testid="alerts-preview-btn"
            className="rounded-none border-white/30 bg-transparent text-white hover:bg-white hover:text-black text-xs">
            {busy ? <Loader2 className="w-3 h-3 animate-spin" /> : 'Send price alert preview'}
          </Button>
        </>
      ) : (
        <div className="flex flex-wrap items-center justify-between gap-3">
          <span className="text-zinc-400">Morning briefing, price alert and earnings preview emails are member benefits.</span>
          <Link to="/membership" data-testid="alerts-upgrade-link" className="text-xs uppercase tracking-[0.2em] bg-white text-black px-3 py-2 hover:bg-zinc-200">Unlock</Link>
        </div>
      )}
    </div>
  );
};

export const useExplainer = () => {
  const [state, setState] = useState(null);
  const explain = async (url) => {
    setState({ url, loading: true });
    try { setState({ url, data: await send(`${API}/markets/filings/explain`, 'POST', { url }) }); } catch (e) { setState(null); toast.error(e.message); }
  };
  const dialog = (
    <Dialog open={!!state} onOpenChange={(o) => !o && setState(null)}>
      <DialogContent className="bg-black border-white/20 max-w-2xl max-h-[85vh] overflow-y-auto" data-testid="explainer-dialog">
        <DialogHeader><DialogTitle className="text-white flex items-center gap-2"><Sparkles className="w-4 h-4" /> Filing explained</DialogTitle></DialogHeader>
        {state?.loading ? (
          <div className="py-12 text-center text-zinc-400 text-sm" data-testid="explainer-loading"><Loader2 className="w-6 h-6 animate-spin mx-auto mb-3 text-white" />Reading the filing…</div>
        ) : state?.data && (
          <div className="space-y-5 text-sm" data-testid="explainer-content">
            <div>
              <p className="text-[10px] uppercase tracking-[0.3em] text-zinc-500">{state.data.form} · {state.data.company}</p>
              <h3 className="text-xl font-bold text-white mt-1" data-testid="explainer-headline">{state.data.headline}</h3>
            </div>
            <section><p className="text-xs uppercase tracking-[0.2em] text-zinc-500 mb-1">What happened</p><p className="text-zinc-200 leading-relaxed">{state.data.what_happened}</p></section>
            <section><p className="text-xs uppercase tracking-[0.2em] text-zinc-500 mb-1">Why it matters</p><p className="text-zinc-200 leading-relaxed">{state.data.why_it_matters}</p></section>
            {state.data.key_numbers?.length > 0 && (
              <section><p className="text-xs uppercase tracking-[0.2em] text-zinc-500 mb-1">Key numbers</p>
                <ul className="space-y-1">{state.data.key_numbers.map((k) => <li key={k} className="font-mono text-white border-l border-white/40 pl-3">{k}</li>)}</ul></section>
            )}
            <p className="border border-white/20 p-3 text-white"><strong>Takeaway:</strong> {state.data.takeaway}</p>
            <a href={state.url} target="_blank" rel="noreferrer" className="text-xs text-zinc-400 hover:text-white inline-flex items-center gap-1">Read the original on sec.gov <ExternalLink className="w-3 h-3" /></a>
            <p className="text-[10px] text-zinc-600">AI summary for information only — not investment advice.</p>
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
  return { explain, dialog };
};

export const ExplainButton = ({ onClick, testId, label = 'Explain' }) => (
  <button onClick={(e) => { e.preventDefault(); e.stopPropagation(); onClick(); }} data-testid={testId}
    className="inline-flex items-center gap-1 text-[10px] uppercase tracking-[0.2em] border border-white/30 text-white px-2 py-1 hover:bg-white hover:text-black transition-colors shrink-0">
    <Sparkles className="w-3 h-3" /> {label}
  </button>
);

export const WeeklyWrapCard = ({ isAdmin }) => {
  const [data, setData] = useState({ episode: null, recording: false });
  const load = useCallback(() => fetch(`${API}/weekly-wrap/latest`, opts).then((r) => r.json()).then(setData).catch(() => {}), []);
  useEffect(() => { load(); }, [load]);
  const ep = data.episode;
  const busy = data.recording || ep?.clip_status === 'processing';
  useEffect(() => {
    if (!busy) return;
    const t = setInterval(load, 10000);
    return () => clearInterval(t);
  }, [busy, load]);
  const record = async () => {
    try { await send(`${API}/weekly-wrap/run`, 'POST'); toast.success('Recording the Weekly Wrap…'); load(); } catch (e) { toast.error(e.message); }
  };
  const makeClip = async () => {
    try { await send(`${API}/briefings/${ep.episode_id}/clip`, 'POST'); toast.success('Cutting a 30-second clip…'); load(); } catch (e) { toast.error(e.message); }
  };
  if (!ep && !isAdmin) return null;
  return (
    <div className="border border-white/20 p-5 flex flex-col lg:flex-row lg:items-center gap-4 min-w-0" data-testid="weekly-wrap-card">
      <div className="flex-1 min-w-0">
        <p className="text-[10px] uppercase tracking-[0.35em] text-zinc-500 flex items-center gap-2"><Mic className="w-3.5 h-3.5" /> Weekly Wrap · Fridays after the close</p>
        <h3 className="text-white font-bold mt-1 leading-snug" data-testid="weekly-wrap-title">{ep ? ep.title : 'The first Weekly Wrap drops this Friday at 4:30 PM ET.'}</h3>
        {data.recording && <p className="text-xs text-zinc-400 mt-1 flex items-center gap-2"><Loader2 className="w-3 h-3 animate-spin" /> Recording the Weekly Wrap…</p>}
      </div>
      <div className="flex flex-col gap-2 w-full lg:w-96 text-white">
        {ep && <audio data-testid="weekly-wrap-audio" controls preload="none" className="w-full" src={`${API}/media/episodes/${ep.episode_id}.mp3`} />}
        {ep && <div className="[&_a]:border-white [&_a:hover]:bg-white [&_a:hover]:text-black"><ClipRow b={ep} isAdmin={isAdmin} onMake={makeClip} /></div>}
        {ep && <a href={`/episode/${ep.episode_id}`} data-testid="weekly-wrap-share-link" className="text-[11px] uppercase tracking-[0.2em] underline underline-offset-4 text-white">Open shareable page</a>}
        {isAdmin && (
          <Button data-testid="weekly-wrap-record-btn" onClick={record} disabled={data.recording} variant="outline"
            className="rounded-none border-white/30 bg-transparent text-white hover:bg-white hover:text-black uppercase tracking-[0.2em] text-xs">Record weekly wrap now</Button>
        )}
      </div>
    </div>
  );
};
