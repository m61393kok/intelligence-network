import React, { useCallback, useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { toast } from 'sonner';
import { Check, ExternalLink, Send, Users } from 'lucide-react';
import { Card, CardContent, CardHeader, CardTitle } from './ui/card';

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;
const ORIGIN = window.location.origin;
const req = async (path, method = 'GET', body) => {
  const r = await fetch(`${API}${path}`, { method, credentials: 'include', headers: body ? { 'Content-Type': 'application/json' } : {}, body: body ? JSON.stringify(body) : undefined });
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof d.detail === 'string' ? d.detail : 'Request failed');
  return d;
};
const btn = 'inline-flex items-center gap-2 border border-white/30 px-3 h-8 text-[11px] uppercase tracking-[0.15em] text-white hover:bg-white hover:text-black transition-colors disabled:opacity-40';

const IgCell = ({ e, onDone }) => {
  const [busy, setBusy] = useState(false);
  const ip = e.ig_post || {};
  if (ip.status === 'posted') return <span className="text-xs text-white flex items-center gap-1" data-testid={`ig-posted-${e.episode_id}`}><Check className="w-3 h-3" />Instagram story</span>;
  const go = () => { setBusy(true); req(`/instagram/post/${e.episode_id}`, 'POST').then(() => toast.success('Story posted to Instagram')).catch((err) => toast.error(err.message)).finally(() => { setBusy(false); onDone(); }); };
  return (
    <>
      {ip.status === 'failed' && <span className="text-xs text-zinc-400" data-testid={`ig-failed-${e.episode_id}`}>Instagram failed: {ip.error}</span>}
      <button type="button" className={btn} disabled={busy || ip.status === 'posting'} onClick={go} data-testid={`ig-post-${e.episode_id}`}>{busy ? 'Posting…' : 'Story to Instagram'}</button>
    </>
  );
};

const PostRow = ({ e, connected, igOk, onDone }) => {
  const [busy, setBusy] = useState(false);
  const xp = e.x_post || {};
  const auto = () => { setBusy(true); req(`/x/post/${e.episode_id}`, 'POST').then(() => { toast.success('Posted to X'); onDone(); }).catch((err) => { toast.error(err.message); onDone(); }).finally(() => setBusy(false)); };
  return (
    <div className="flex flex-wrap items-center gap-3 py-3 border-b border-white/10" data-testid={`x-row-${e.episode_id}`}>
      <span className="flex-1 min-w-[12rem] text-sm text-white truncate">{e.title}</span>
      {xp.status === 'posted' && <a href={xp.url} target="_blank" rel="noreferrer" className="text-xs text-white underline flex items-center gap-1" data-testid={`x-posted-${e.episode_id}`}><Check className="w-3 h-3" />On X{xp.with_clip ? ' · with clip' : ''}</a>}
      {xp.note && <span className="text-xs text-zinc-500" data-testid={`x-note-${e.episode_id}`}>{xp.note}</span>}
      {xp.status === 'failed' && <span className="text-xs text-zinc-400" data-testid={`x-failed-${e.episode_id}`}>Failed: {xp.error}</span>}
      {connected && xp.status !== 'posted' && <button type="button" className={btn} disabled={busy || xp.status === 'posting'} onClick={auto} data-testid={`x-autopost-${e.episode_id}`}><Send className="w-3 h-3" />{busy ? 'Posting…' : 'Post now'}</button>}
      <a className={btn} target="_blank" rel="noreferrer" href={`https://x.com/intent/post?text=${encodeURIComponent(e.post_text)}`} data-testid={`x-onetap-${e.episode_id}`}><ExternalLink className="w-3 h-3" />Post it yourself</a>
      {igOk && <IgCell e={e} onDone={onDone} />}
    </div>
  );
};

export const XCard = () => {
  const [st, setSt] = useState(null);
  const [ig, setIg] = useState(null);
  const [eps, setEps] = useState([]);
  const [params, setParams] = useSearchParams();
  const load = useCallback(() => {
    req(`/x/status?origin_url=${encodeURIComponent(ORIGIN)}`).then(setSt).catch(() => {});
    req('/x/recent').then((d) => setEps(d.episodes)).catch(() => {});
    req('/instagram/status').then(setIg).catch(() => {});
  }, []);
  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    const f = params.get('x');
    if (!f) return;
    f === 'connected' ? toast.success('X account connected') : toast.error('X connection failed');
    setParams({}, { replace: true });
  }, [params, setParams]);
  if (!st) return null;
  const connect = () => req('/x/connect', 'POST', { origin_url: ORIGIN }).then((d) => { window.location.href = d.auth_url; }).catch((e) => toast.error(e.message));
  const disconnect = () => req('/x/disconnect', 'POST').then(load);
  const toggle = () => req('/x/settings', 'PUT', { auto_post: !st.auto_post }).then(load).catch((e) => toast.error(e.message));
  const igToggle = () => req('/instagram/settings', 'PUT', { auto_post: !ig.auto_post }).then(load).catch((e) => toast.error(e.message));
  return (
    <Card className="bg-card border-white/10" data-testid="x-card">
      <CardHeader><CardTitle className="font-headline text-lg text-white">Social auto-posting · X & Instagram</CardTitle></CardHeader>
      <CardContent className="space-y-4 text-sm">
        {st.connected ? (
          <div className="flex flex-wrap items-center gap-3">
            <p className="text-white flex items-center gap-2" data-testid="x-connected"><Check className="w-4 h-4" />Connected as @{st.username}</p>
            <button type="button" onClick={toggle} className={btn} data-testid="x-autopost-toggle">{st.auto_post ? 'Auto-post: on' : 'Auto-post: off'}</button>
            <button type="button" onClick={disconnect} className={btn} data-testid="x-disconnect-btn">Disconnect</button>
            {!st.can_attach_clips && <button type="button" onClick={connect} className={btn} data-testid="x-reconnect-clips-btn">Reconnect to attach clips</button>}
          </div>
        ) : (
          <div className="space-y-2">
            <p className="text-zinc-400" data-testid="x-status-text">{st.credentials_configured ? 'Connect your X account so every new briefing and Weekly Wrap posts automatically.' : 'Your X app keys aren\u2019t added yet. Until then, use “Post it yourself” below.'}</p>
            <p className="text-xs text-zinc-500">Callback URL for your X app: <span className="font-mono text-zinc-300 break-all" data-testid="x-redirect-uri">{st.redirect_uri}</span></p>
            <button type="button" onClick={connect} disabled={!st.credentials_configured} className={btn} data-testid="x-connect-btn">Connect X</button>
          </div>
        )}
        <div className="border border-white/10 p-3 flex flex-wrap items-center gap-3" data-testid="ig-status">
          <span className="text-white">Instagram · @wallstreetterminal</span>
          {!ig?.configured && <span className="text-zinc-400 text-xs">Not linked yet — add your Instagram access token to post story cards automatically.</span>}
          {ig?.configured && ig.ok && <span className="text-xs text-white flex items-center gap-1" data-testid="ig-connected"><Check className="w-3 h-3" />Linked as @{ig.username}</span>}
          {ig?.configured && !ig.ok && <span className="text-xs text-zinc-400" data-testid="ig-error">{ig.error}</span>}
          {ig?.configured && <button type="button" onClick={igToggle} className={btn} data-testid="ig-autopost-toggle">{ig.auto_post ? 'Auto-post stories: on' : 'Auto-post stories: off'}</button>}
        </div>
        <div data-testid="x-recent">{eps.map((e) => <PostRow key={e.episode_id} e={e} connected={st.connected} igOk={!!ig?.ok} onDone={load} />)}</div>
      </CardContent>
    </Card>
  );
};

export const FollowersCard = () => {
  const [d, setD] = useState(null);
  const [x, setX] = useState('');
  const [ig, setIg] = useState('');
  useEffect(() => { req('/public/social/followers').then((r) => { setD(r); setX(String(r.x)); setIg(String(r.instagram)); }).catch(() => {}); }, []);
  if (!d) return null;
  const save = () => req('/social/followers', 'PUT', { x: Number(x) || 0, instagram: Number(ig) || 0 }).then(() => toast.success('Follower counts saved')).catch((e) => toast.error(e.message));
  const inp = 'w-32 bg-black border border-white/20 text-white px-2 h-8 font-mono';
  return (
    <Card className="bg-card border-white/10" data-testid="followers-card">
      <CardHeader><CardTitle className="font-headline text-lg text-white flex items-center gap-2"><Users className="w-4 h-4" />Homepage follower counter</CardTitle></CardHeader>
      <CardContent className="space-y-3 text-sm">
        <p className="text-zinc-400" data-testid="followers-youtube">YouTube: {d.youtube_auto ? `${d.youtube.toLocaleString()} subscribers (updates automatically)` : 'updates automatically once your channel is connected'}</p>
        <div className="flex flex-wrap items-center gap-3">
          <label className="text-zinc-400">X <input type="number" min="0" value={x} onChange={(e) => setX(e.target.value)} className={inp} data-testid="followers-x-input" /></label>
          {d.instagram_auto ? <span className="text-zinc-400" data-testid="followers-instagram-auto">Instagram: {d.instagram.toLocaleString()} (updates automatically)</span> : <label className="text-zinc-400">Instagram <input type="number" min="0" value={ig} onChange={(e) => setIg(e.target.value)} className={inp} data-testid="followers-instagram-input" /></label>}
          <button type="button" onClick={save} className={btn} data-testid="followers-save-btn">Save</button>
        </div>
      </CardContent>
    </Card>
  );
};
