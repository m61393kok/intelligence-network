import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Card, CardContent, CardHeader, CardTitle } from '../ui/card';
import { Button } from '../ui/button';
import { Switch } from '../ui/switch';
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '../ui/dialog';
import { toast } from 'sonner';
import { Bell, CalendarDays, Loader2, Mic, Sparkles, ExternalLink } from 'lucide-react';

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

export const BriefingCard = ({ isAdmin }) => {
  const [data, setData] = useState({ briefings: [], recording: false });
  const load = useCallback(() => fetch(`${API}/briefings?limit=1`, opts).then((r) => r.json()).then(setData).catch(() => {}), []);
  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    if (!data.recording) return;
    const t = setInterval(load, 8000);
    return () => clearInterval(t);
  }, [data.recording, load]);
  const record = async () => {
    try { await send(`${API}/briefings/run`, 'POST', { slot: 'briefing-0830' }); toast.success('Recording a fresh briefing…'); load(); } catch (e) { toast.error(e.message); }
  };
  const b = data.briefings[0];
  return (
    <div className="border border-white bg-white text-black p-6 flex flex-col lg:flex-row lg:items-center gap-6" data-testid="briefing-card">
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
      <div className="flex flex-col gap-3 lg:w-96">
        {b?.audio_status === 'ready' && <audio data-testid="briefing-audio" controls preload="none" className="w-full" src={`${API}/media/episodes/${b.episode_id}.mp3`} />}
        {isAdmin && (
          <Button data-testid="briefing-record-btn" onClick={record} disabled={data.recording}
            className="rounded-none bg-black text-white hover:bg-zinc-800 uppercase tracking-[0.2em] text-xs">Record briefing now</Button>
        )}
      </div>
    </div>
  );
};

export const EarningsCard = ({ refreshKey }) => {
  const [items, setItems] = useState(null);
  useEffect(() => { fetch(`${API}/markets/earnings`, opts).then((r) => r.json()).then((d) => setItems(d.items || [])).catch(() => setItems([])); }, [refreshKey]);
  const hour = (h) => ({ bmo: 'Before open', amc: 'After close', dmh: 'During market' }[h] || 'Time TBD');
  return (
    <Card className="bg-card border-white/10" data-testid="earnings-card">
      <CardHeader className="pb-2"><Title icon={CalendarDays}>Earnings this week · watchlist</Title></CardHeader>
      <CardContent>
        {items === null ? <p className="text-xs text-zinc-500">Loading…</p> : items.length ? items.map((e) => (
          <div key={`${e.symbol}-${e.date}`} className="flex items-center gap-3 py-2.5 border-b border-white/5 text-sm" data-testid={`earnings-row-${e.symbol}`}>
            <span className="font-mono font-semibold text-white w-16">{e.symbol}</span>
            <span className="text-zinc-300 flex-1">{new Date(`${e.date}T12:00:00`).toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric' })} · {hour(e.hour)}</span>
            <span className="font-mono text-xs text-zinc-400">EPS est {e.epsEstimate ?? '—'}{e.epsActual != null && ` · act ${e.epsActual}`}</span>
          </div>
        )) : <p className="text-sm text-zinc-400" data-testid="earnings-empty">None of your watchlist stocks report earnings this week.</p>}
      </CardContent>
    </Card>
  );
};

export const AlertsPanel = () => {
  const [s, setS] = useState(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => { fetch(`${API}/alerts/settings`, opts).then((r) => r.json()).then(setS).catch(() => {}); }, []);
  if (!s) return null;
  const toggle = async (enabled) => {
    try { await send(`${API}/alerts/settings`, 'PUT', { enabled }); setS({ ...s, enabled }); toast.success(enabled ? 'Price alerts on' : 'Price alerts off'); } catch (e) { toast.error(e.message); }
  };
  const preview = async () => {
    setBusy(true);
    try { const d = await send(`${API}/alerts/preview`, 'POST'); toast.success(`Preview sent to ${d.to}`); } catch (e) { toast.error(e.message); } finally { setBusy(false); }
  };
  return (
    <div className="flex flex-wrap items-center gap-4 border border-white/10 p-4 text-sm" data-testid="alerts-panel">
      <Bell className="w-4 h-4 text-white" />
      <span className="flex-1 text-zinc-300 min-w-[200px]">Email me a summary of watchlist stocks that move 5%+ — sent after the 4 PM close</span>
      {s.eligible ? (
        <>
          <Switch checked={s.enabled} onCheckedChange={toggle} data-testid="alerts-toggle" />
          <Button size="sm" variant="outline" onClick={preview} disabled={busy} data-testid="alerts-preview-btn"
            className="rounded-none border-white/30 bg-transparent text-white hover:bg-white hover:text-black text-xs">
            {busy ? <Loader2 className="w-3 h-3 animate-spin" /> : 'Send preview'}
          </Button>
        </>
      ) : (
        <Link to="/membership" data-testid="alerts-upgrade-link" className="text-xs uppercase tracking-[0.2em] bg-white text-black px-3 py-2 hover:bg-zinc-200">Members only · Unlock</Link>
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

export const ExplainButton = ({ onClick, testId }) => (
  <button onClick={(e) => { e.preventDefault(); e.stopPropagation(); onClick(); }} data-testid={testId}
    className="inline-flex items-center gap-1 text-[10px] uppercase tracking-[0.2em] border border-white/30 text-white px-2 py-1 hover:bg-white hover:text-black transition-colors shrink-0">
    <Sparkles className="w-3 h-3" /> Explain
  </button>
);
