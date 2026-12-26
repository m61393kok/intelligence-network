import React, { useState, useEffect, useCallback } from 'react';
import { useSearchParams } from 'react-router-dom';
import DashboardLayout from '../components/layout/DashboardLayout';
import { useAuth } from '../App';
import { Button } from '../components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '../components/ui/card';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '../components/ui/select';
import { Badge } from '../components/ui/badge';
import { toast } from 'sonner';
import { XCard, FollowersCard } from '../components/SocialAdmin';
import { DriveScriptsCard } from '../components/DriveScriptsCard';
import { motion } from 'framer-motion';
import { Send, Play, Music, Youtube, Radio, RefreshCw, ExternalLink, Check, Clock, Copy, Mic, Rss, Unplug } from 'lucide-react';

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;
const ORIGIN = window.location.origin;

const PLATFORMS = [
  { id: 'Spotify', icon: Radio, mode: 'Auto · via podcast feed' },
  { id: 'Apple Podcasts', icon: Music, mode: 'Auto · via podcast feed' },
  { id: 'YouTube', icon: Youtube, mode: 'Auto · uploads video' },
  { id: 'TikTok', icon: Play, mode: 'Manual for now' },
  { id: 'X', icon: ExternalLink, mode: 'Manual for now' },
  { id: 'LinkedIn', icon: ExternalLink, mode: 'Manual for now' },
  { id: 'YouTube Shorts', icon: Youtube, mode: 'Manual for now' },
];

const slug = (s) => s.toLowerCase().replace(/\s+/g, '-');
const post = (url, body) => fetch(url, { method: 'POST', credentials: 'include', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body || {}) });
const copy = (text) => { navigator.clipboard?.writeText(text); toast.success('Copied'); };

const SectionTitle = ({ children, icon: Icon }) => (
  <CardTitle className="font-headline text-white uppercase tracking-wider text-sm flex items-center gap-2">
    {Icon && <Icon className="w-4 h-4" />}{children}
  </CardTitle>
);

const AudioPanel = ({ episode, onProduce, producing }) => {
  if (!episode) return null;
  const status = episode.audio_status;
  return (
    <div className="mt-5 p-4 border border-white/10 bg-black space-y-3" data-testid="episode-audio-panel">
      <div className="flex items-center justify-between gap-3">
        <div className="flex items-center gap-2 text-sm text-white"><Mic className="w-4 h-4" /> Episode audio</div>
        <Badge data-testid="episode-audio-status" className="bg-white/10 font-mono text-xs">{status || 'not produced'}</Badge>
      </div>
      {status === 'ready' && (
        <audio data-testid="episode-audio-player" controls preload="none" className="w-full" src={`${API}/media/episodes/${episode.episode_id}.mp3`} />
      )}
      {status === 'failed' && <p className="text-xs text-zinc-400" data-testid="episode-audio-error">{episode.audio_error}</p>}
      {status === 'processing' ? (
        <p className="text-xs text-zinc-400 flex items-center gap-2"><RefreshCw className="w-3 h-3 animate-spin" /> Alex & Sophie are recording… this takes 1–3 minutes.</p>
      ) : (
        <Button data-testid="produce-audio-btn" onClick={onProduce} disabled={producing} variant="outline"
          className="rounded-none border-white/30 text-white bg-transparent hover:bg-white hover:text-black text-xs uppercase tracking-[0.2em]">
          {status === 'ready' ? 'Re-record audio' : 'Produce audio with AI voices'}
        </Button>
      )}
    </div>
  );
};

const FeedCard = ({ feed }) => (
  <Card className="bg-card border-white/10" data-testid="podcast-feed-card">
    <CardHeader><SectionTitle icon={Rss}>Podcast feed</SectionTitle></CardHeader>
    <CardContent className="space-y-3">
      <p className="text-xs text-zinc-400">Submit this link once to Spotify and Apple Podcasts. Every episode you publish to them appears automatically.</p>
      <div className="flex gap-2">
        <input readOnly value={feed?.feed_url || ''} data-testid="podcast-feed-url" className="flex-1 bg-black border border-white/10 text-xs text-white px-2 py-2 font-mono" />
        <Button size="icon" data-testid="copy-feed-url-btn" onClick={() => copy(feed.feed_url)} className="rounded-none bg-white text-black hover:bg-zinc-200"><Copy className="w-4 h-4" /></Button>
      </div>
      <p className="text-xs text-zinc-500" data-testid="feed-episode-count">{feed?.episodes_in_feed ?? 0} episode(s) live in feed</p>
      <div className="flex flex-col gap-1 text-xs">
        <a data-testid="spotify-submit-link" href="https://creators.spotify.com/" target="_blank" rel="noreferrer" className="text-white underline underline-offset-4">Submit to Spotify for Creators →</a>
        <a data-testid="apple-submit-link" href="https://podcastsconnect.apple.com/" target="_blank" rel="noreferrer" className="text-white underline underline-offset-4">Submit to Apple Podcasts Connect →</a>
      </div>
    </CardContent>
  </Card>
);

const YouTubeCard = ({ yt, onConnect, onDisconnect }) => (
  <Card className="bg-card border-white/10" data-testid="youtube-card">
    <CardHeader><SectionTitle icon={Youtube}>YouTube channel</SectionTitle></CardHeader>
    <CardContent className="space-y-3 text-xs">
      {!yt ? <p className="text-zinc-500">Loading…</p> : yt.connected ? (
        <>
          <p className="text-white flex items-center gap-2" data-testid="youtube-connected"><Check className="w-4 h-4" /> Connected: {yt.channel_title || 'your channel'}</p>
          <Button data-testid="youtube-disconnect-btn" onClick={onDisconnect} variant="outline" className="rounded-none border-white/30 bg-transparent text-white hover:bg-white hover:text-black text-xs">
            <Unplug className="w-3 h-3 mr-2" /> Disconnect
          </Button>
        </>
      ) : (
        <>
          {!yt.credentials_configured && (
            <p className="text-zinc-400" data-testid="youtube-keys-missing">Your YouTube app keys aren't added yet. Once they are, connect your channel here.</p>
          )}
          <p className="text-zinc-500">Authorized redirect URI for your Google Cloud app:</p>
          <div className="flex gap-2">
            <input readOnly value={yt.redirect_uri} data-testid="youtube-redirect-uri" className="flex-1 bg-black border border-white/10 text-white px-2 py-2 font-mono" />
            <Button size="icon" data-testid="copy-redirect-uri-btn" onClick={() => copy(yt.redirect_uri)} className="rounded-none bg-white text-black hover:bg-zinc-200"><Copy className="w-4 h-4" /></Button>
          </div>
          <Button data-testid="youtube-connect-btn" onClick={onConnect} disabled={!yt.credentials_configured}
            className="w-full rounded-none bg-white text-black hover:bg-zinc-200 uppercase tracking-[0.2em] text-xs">
            Connect YouTube
          </Button>
        </>
      )}
    </CardContent>
  </Card>
);

const ClipRefreshCard = () => {
  const [st, setSt] = React.useState(null);
  const load = React.useCallback(() => fetch(`${API}/clips/refresh-status`, { credentials: 'include' }).then((r) => r.json()).then(setSt).catch(() => {}), []);
  React.useEffect(() => { load(); const t = setInterval(load, 10000); return () => clearInterval(t); }, [load]);
  const start = async () => {
    const r = await post(`${API}/clips/refresh-all`);
    const d = await r.json();
    if (!r.ok) { toast.error(d.detail || 'Could not start'); return; }
    toast.success(d.queued ? `Re-cutting ${d.queued} clip(s) with the new artwork` : 'No clips to refresh');
    load();
  };
  return (
    <Card className="bg-card border-white/10" data-testid="clip-refresh-card">
      <CardHeader><SectionTitle icon={Clock}>Refresh clips</SectionTitle></CardHeader>
      <CardContent className="space-y-3 text-sm">
        <p className="text-zinc-400">Re-cut every vertical clip so it carries the current Wall Street Terminal artwork.</p>
        {st && <p className="font-mono text-xs text-zinc-500" data-testid="clip-refresh-status">{st.running ? `Working… ${st.processing} left · ` : ''}{st.ready} clip(s) ready</p>}
        <Button data-testid="clip-refresh-btn" onClick={start} disabled={st?.running} className="rounded-none bg-white text-black hover:bg-zinc-200 text-xs uppercase tracking-[0.2em]">{st?.running ? 'Refreshing…' : 'Re-cut all clips'}</Button>
      </CardContent>
    </Card>
  );
};

const QueueItem = ({ item, title, idx }) => (
  <motion.div initial={{ opacity: 0, x: 20 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: idx * 0.05 }}
    className="p-3 bg-black border border-white/5 space-y-2" data-testid={`queue-item-${item.publish_id}`}>
    <p className="text-sm text-white truncate">{title}</p>
    <div className="space-y-1">
      {Object.entries(item.results || {}).map(([platform, r]) => (
        <div key={platform} className="flex items-center justify-between text-xs font-mono">
          <span className="text-zinc-400">{platform}</span>
          {r.url ? <a href={r.url} target="_blank" rel="noreferrer" className="text-white underline">watch</a>
            : <span className={r.status === 'failed' ? 'text-zinc-500 line-through' : 'text-white'} title={r.error || r.note}>{r.status}</span>}
        </div>
      ))}
    </div>
    <div className="flex items-center justify-between">
      <Badge className="text-xs bg-white/10" data-testid={`queue-status-${item.publish_id}`}>{item.status}</Badge>
      <span className="font-mono text-xs text-zinc-600">{new Date(item.created_at).toLocaleDateString()}</span>
    </div>
  </motion.div>
);

const Publishing = () => {
  const { user } = useAuth();
  const isAdmin = !!user?.is_admin;
  const [params, setParams] = useSearchParams();
  const [episodes, setEpisodes] = useState([]);
  const [queue, setQueue] = useState([]);
  const [feed, setFeed] = useState(null);
  const [yt, setYt] = useState(null);
  const [selectedEpisode, setSelectedEpisode] = useState('');
  const [selectedPlatforms, setSelectedPlatforms] = useState([]);
  const [busy, setBusy] = useState('');

  const fetchData = useCallback(async () => {
    const opts = { credentials: 'include' };
    const [e, q, f] = await Promise.all([fetch(`${API}/episodes?limit=20`, opts), fetch(`${API}/publish/queue?limit=20`, opts), fetch(`${API}/podcast/feed-info`, opts)]);
    if (e.ok) setEpisodes((await e.json()).episodes);
    if (q.ok) setQueue((await q.json()).queue);
    if (f.ok) setFeed(await f.json());
    if (isAdmin) {
      const y = await fetch(`${API}/youtube/status?origin_url=${encodeURIComponent(ORIGIN)}`, opts);
      if (y.ok) setYt(await y.json());
    }
  }, [isAdmin]);

  useEffect(() => { fetchData(); }, [fetchData]);

  useEffect(() => {
    const flag = params.get('youtube');
    if (!flag) return;
    flag === 'connected' ? toast.success('YouTube channel connected') : toast.error('YouTube connection failed');
    setParams({}, { replace: true });
  }, [params, setParams]);

  const episode = episodes.find((e) => e.episode_id === selectedEpisode);
  const pending = episode?.audio_status === 'processing' || queue.some((q) => q.status === 'publishing');
  useEffect(() => {
    if (!pending) return;
    const t = setInterval(fetchData, 5000);
    return () => clearInterval(t);
  }, [pending, fetchData]);

  const run = async (key, fn) => {
    setBusy(key);
    try { await fn(); } catch (err) { toast.error(err.message); } finally { setBusy(''); }
  };
  const ok = async (res) => { const d = await res.json(); if (!res.ok) throw new Error(d.detail || 'Request failed'); return d; };

  const produceAudio = () => run('audio', async () => {
    await ok(await post(`${API}/episodes/${selectedEpisode}/audio`));
    toast.success('Recording started');
    fetchData();
  });
  const connectYt = () => run('yt', async () => { window.location.href = (await ok(await post(`${API}/youtube/connect`, { origin_url: ORIGIN }))).auth_url; });
  const disconnectYt = () => run('yt', async () => { await ok(await post(`${API}/youtube/disconnect`)); fetchData(); });
  const publish = () => run('publish', async () => {
    await ok(await post(`${API}/publish`, { episode_id: selectedEpisode, platforms: selectedPlatforms }));
    toast.success('Publishing started');
    setSelectedPlatforms([]);
    fetchData();
  });
  const toggle = (id) => setSelectedPlatforms((p) => (p.includes(id) ? p.filter((x) => x !== id) : [...p, id]));
  const titleOf = (id) => episodes.find((e) => e.episode_id === id)?.title || 'Episode';

  return (
    <DashboardLayout>
      <div className="p-6 lg:p-8 border-b border-white/10">
        <h1 className="font-display text-2xl lg:text-3xl text-white" data-testid="publishing-title">Publishing Hub</h1>
        <p className="font-body text-zinc-400 mt-1">Record, then ship episodes to Spotify, Apple Podcasts and YouTube</p>
      </div>
      <div className="p-6 lg:p-8 grid lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 space-y-6">
          {!isAdmin ? (
            <Card className="bg-card border-white/10" data-testid="publishing-admin-only"><CardContent className="p-6 text-sm text-zinc-400">Publishing is managed by the network admin. You can follow the show with the podcast feed.</CardContent></Card>
          ) : (
            <>
              <Card className="bg-card border-white/10">
                <CardHeader><SectionTitle>1 · Select episode</SectionTitle></CardHeader>
                <CardContent>
                  <Select value={selectedEpisode} onValueChange={setSelectedEpisode}>
                    <SelectTrigger className="bg-black border-white/10 text-white" data-testid="publish-episode-select"><SelectValue placeholder="Choose an episode" /></SelectTrigger>
                    <SelectContent className="bg-card border-white/10">
                      {episodes.map((ep) => <SelectItem key={ep.episode_id} value={ep.episode_id}>{ep.title}</SelectItem>)}
                    </SelectContent>
                  </Select>
                  <AudioPanel episode={episode} onProduce={produceAudio} producing={busy === 'audio'} />
                </CardContent>
              </Card>
              <Card className="bg-card border-white/10">
                <CardHeader><SectionTitle>2 · Select platforms</SectionTitle></CardHeader>
                <CardContent>
                  <div className="grid md:grid-cols-2 gap-3">
                    {PLATFORMS.map(({ id, icon: Icon, mode }) => {
                      const on = selectedPlatforms.includes(id);
                      return (
                        <button key={id} data-testid={`platform-${slug(id)}`} onClick={() => toggle(id)}
                          className={`flex items-center gap-3 p-4 border transition-colors ${on ? 'bg-white/10 border-white/40 text-white' : 'bg-black border-white/10 text-zinc-400 hover:border-white/25'}`}>
                          <Icon className="w-5 h-5" />
                          <div className="flex-1 text-left"><p className="text-sm">{id}</p><p className="font-mono text-[11px] text-zinc-500">{mode}</p></div>
                          {on && <Check className="w-4 h-4" />}
                        </button>
                      );
                    })}
                  </div>
                  <div className="mt-6 flex justify-end">
                    <Button onClick={publish} data-testid="publish-btn" disabled={busy === 'publish' || !selectedEpisode || !selectedPlatforms.length}
                      className="rounded-none bg-white text-black hover:bg-zinc-200 px-8 uppercase tracking-[0.2em] text-xs">
                      {busy === 'publish' ? <RefreshCw className="w-4 h-4 mr-2 animate-spin" /> : <Send className="w-4 h-4 mr-2" />}Publish
                    </Button>
                  </div>
                </CardContent>
              </Card>
            </>
          )}
        </div>
        <div className="space-y-6">
          <FeedCard feed={feed} />
          {isAdmin && <YouTubeCard yt={yt} onConnect={connectYt} onDisconnect={disconnectYt} />}
          {isAdmin && <XCard />}
          {isAdmin && <FollowersCard />}
          {isAdmin && <DriveScriptsCard />}
          {isAdmin && <ClipRefreshCard />}
          <Card className="bg-card border-white/10">
            <CardHeader><SectionTitle icon={Clock}>Publishing activity</SectionTitle></CardHeader>
            <CardContent className="space-y-3" data-testid="publish-queue">
              {queue.length ? queue.map((item, i) => <QueueItem key={item.publish_id} item={item} idx={i} title={titleOf(item.episode_id)} />)
                : <p className="text-sm text-zinc-500 text-center py-6">Nothing published yet</p>}
            </CardContent>
          </Card>
        </div>
      </div>
    </DashboardLayout>
  );
};

export default Publishing;
