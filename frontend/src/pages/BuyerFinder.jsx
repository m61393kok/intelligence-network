import React, { useCallback, useEffect, useState } from 'react';
import { toast } from 'sonner';
import { Search, Play, Download, Loader2, X } from 'lucide-react';
import { useAuth } from '../App';
import { call } from '../components/gm/common';
import { Shell, inp } from '../components/svc/Shell';
import { Dashboard } from '../components/bf/Dashboard';
import { LeadDetail } from '../components/bf/LeadDetail';
import { ProfileForm, SourcesPanel } from '../components/bf/Setup';
import { BookingSettings } from '../components/bf/BookingSettings';

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;
const TABS = ['dashboard', 'leads', 'add a post', 'setup', 'booking', 'sources'];
const btn = 'inline-flex items-center gap-2 border border-white/30 px-4 h-10 text-[11px] uppercase tracking-[0.2em] hover:bg-white hover:text-black transition-colors disabled:opacity-40';

const ManualAdd = ({ profileId, onQueued }) => {
  const [f, setF] = useState({ platform: 'linkedin', url: '', text: '', author: '' });
  const submit = (e) => { e.preventDefault(); call('/buyer-finder/manual', 'POST', { ...f, profile_id: profileId }).then(() => { toast.success('Post queued for scoring'); setF({ ...f, url: '', text: '', author: '' }); onQueued(); }).catch((err) => toast.error(err.message)); };
  return (
    <form onSubmit={submit} className="grid md:grid-cols-2 gap-3 max-w-3xl" data-testid="bf-manual-form">
      <select value={f.platform} onChange={(e) => setF({ ...f, platform: e.target.value })} className={inp} data-testid="bf-manual-platform">{['linkedin', 'facebook', 'instagram', 'tiktok', 'other'].map((p) => <option key={p}>{p}</option>)}</select>
      <input required value={f.url} onChange={(e) => setF({ ...f, url: e.target.value })} placeholder="https://… post link" className={inp} data-testid="bf-manual-url" />
      <input value={f.author} onChange={(e) => setF({ ...f, author: e.target.value })} placeholder="Author as shown (optional)" className={inp} data-testid="bf-manual-author" />
      <textarea rows={4} value={f.text} onChange={(e) => setF({ ...f, text: e.target.value })} placeholder="Paste the post text (needed for posts behind a login)" className={`${inp} h-auto py-2 md:col-span-2`} data-testid="bf-manual-text" />
      <button type="submit" disabled={!profileId} className={`${btn} md:col-span-2 justify-center bg-white text-black`} data-testid="bf-manual-submit">Qualify and score this post</button>
    </form>
  );
};

const LeadRow = ({ l, onOpen }) => (
  <button type="button" onClick={() => onOpen(l.lead_id)} className="w-full text-left grid grid-cols-[3rem_1fr_auto] gap-4 items-center py-3 border-b border-white/10 hover:bg-white/5 px-2" data-testid={`bf-lead-${l.lead_id}`}>
    <span className={`text-lg font-bold text-center ${l.tier === 'hot' ? 'bg-white text-black' : ''}`}>{l.score}</span>
    <span className="min-w-0">
      <span className="block text-sm text-white truncate">{l.requested || l.title || 'Buying request'}</span>
      <span className="block text-xs text-zinc-500 truncate">{[l.company || l.full_name || l.author, l.country, l.platform, l.published_at?.slice(0, 10)].filter(Boolean).join(' · ')}</span>
    </span>
    <span className="text-[10px] uppercase tracking-[0.2em] text-zinc-400">{l.reply_count ? `${l.reply_count} repl${l.reply_count > 1 ? 'ies' : 'y'} · ` : ''}{l.tier} · {l.status}</span>
  </button>
);

export default function BuyerFinder() {
  const { user } = useAuth();
  const [tab, setTab] = useState('dashboard');
  const [profiles, setProfiles] = useState([]);
  const [pid, setPid] = useState('');
  const [sources, setSources] = useState([]);
  const [stats, setStats] = useState(null);
  const [leads, setLeads] = useState({ leads: [], total: 0 });
  const [filters, setFilters] = useState({ q: '', tier: '', platform: '', status: '' });
  const [runs, setRuns] = useState([]);
  const [open, setOpen] = useState(null);
  const [mail, setMail] = useState(null);
  const profile = profiles.find((p) => p.profile_id === pid);
  const running = runs.some((r) => r.status === 'running');

  const loadProfiles = useCallback(() => call('/buyer-finder/profiles').then((d) => { setProfiles(d.profiles); setPid((cur) => cur || d.profiles[0]?.profile_id || ''); }).catch(() => {}), []);
  const load = useCallback(() => {
    if (!pid) return;
    const qs = new URLSearchParams({ profile_id: pid, ...Object.fromEntries(Object.entries(filters).filter(([, v]) => v)) });
    call(`/buyer-finder/stats?profile_id=${pid}`).then(setStats).catch(() => {});
    call(`/buyer-finder/leads?${qs}`).then(setLeads).catch(() => {});
    call(`/buyer-finder/runs?profile_id=${pid}`).then((d) => setRuns(d.runs)).catch(() => {});
  }, [pid, filters]);
  useEffect(() => { if (user?.is_admin) { call('/buyer-finder/mailbox').then(setMail).catch(() => {}); loadProfiles(); call('/buyer-finder/sources').then((d) => setSources(d.sources)).catch(() => {}); } }, [user, loadProfiles]);
  useEffect(() => { const t = setTimeout(load, 250); return () => clearTimeout(t); }, [load]);
  useEffect(() => { const id = new URLSearchParams(window.location.search).get('lead'); if (id && user?.is_admin) call(`/buyer-finder/leads/${id}`).then(setOpen).catch(() => {}); }, [user]);
  useEffect(() => { if (!running) return undefined; const t = setInterval(load, 8000); return () => clearInterval(t); }, [running, load]);

  if (!user?.is_admin) return <Shell testid="bf-page"><p className="text-zinc-400" data-testid="bf-admin-only">Buyer Finder is available to Wall Street Terminal admins.</p></Shell>;
  const run = () => call(`/buyer-finder/profiles/${pid}/run`, 'POST').then(() => { toast.success('Search started — this takes a few minutes'); load(); }).catch((e) => toast.error(e.message));
  const openLead = (id) => call(`/buyer-finder/leads/${id}`).then(setOpen).catch((e) => toast.error(e.message));
  const last = runs[0];
  const syncMail = () => call('/buyer-finder/mailbox/sync', 'POST').then((r) => { toast.success(`${r.new} new repl${r.new === 1 ? 'y' : 'ies'} matched`); call('/buyer-finder/mailbox').then(setMail); load(); }).catch((e) => toast.error(e.message));

  return (
    <Shell testid="bf-page">
      <p className="text-[10px] uppercase tracking-[0.4em] text-zinc-500">Services · Sales intelligence</p>
      <h1 className="text-4xl sm:text-5xl lg:text-6xl font-bold tracking-tight mt-4">AI Buyer Finder</h1>
      <p className="text-zinc-400 mt-4 max-w-2xl">Finds real, public buying requests for what you sell, scores them 0–100 and drafts outreach you approve. Every lead links to its original post.</p>
      <div className="flex flex-wrap items-center gap-3 mt-8">
        {profiles.length > 0 && <select value={pid} onChange={(e) => setPid(e.target.value)} className={`${inp} w-72`} data-testid="bf-profile-select">{profiles.map((p) => <option key={p.profile_id} value={p.profile_id}>{p.name}</option>)}</select>}
        <button type="button" onClick={run} disabled={!pid || running} className={`${btn} bg-white text-black`} data-testid="bf-run-btn">{running ? <Loader2 className="w-4 h-4 animate-spin" /> : <Play className="w-4 h-4" />}{running ? 'Searching…' : 'Run search now'}</button>
        {pid && ['csv', 'xlsx', 'json', 'hubspot', 'salesforce'].map((f) => <a key={f} href={`${API}/buyer-finder/export?format=${f}&profile_id=${pid}`} className={btn} data-testid={`bf-export-${f}`}><Download className="w-3.5 h-3.5" />{f}</a>)}
      </div>
      {mail && (
        <p className="text-xs text-zinc-500 mt-3 flex flex-wrap items-center gap-3" data-testid="bf-mailbox">
          {mail.connected.length ? `Replies matched from ${mail.connected.join(' & ')}${mail.last_sync_at ? ` · last checked ${new Date(mail.last_sync_at).toLocaleString()}` : ''}` : 'No inbox connected for reply tracking'}
          {Object.keys(mail.last_errors || {}).length > 0 && <span className="text-zinc-300">· {Object.entries(mail.last_errors).map(([k, v]) => `${k}: ${v}`).join('; ')}</span>}
          {mail.connected.length > 0 && <button type="button" onClick={syncMail} className="underline text-white" data-testid="bf-mailbox-sync">Check replies now</button>}
        </p>
      )}
      {last && <p className="text-xs text-zinc-500 mt-3" data-testid="bf-last-run">Last search {new Date(last.started_at).toLocaleString()} · {last.status}{last.status === 'done' && ` · ${last.found} posts checked, ${last.new} new, ${last.updated} updated, ${last.skipped} not buyers`}{last.errors && Object.keys(last.errors).length > 0 && ` · skipped: ${Object.entries(last.errors).map(([k, v]) => `${k} (${v})`).join('; ')}`}</p>}
      <div className="flex flex-wrap gap-1 mt-10 border-b border-white/10">
        {TABS.map((t) => <button key={t} type="button" onClick={() => setTab(t)} className={`px-4 h-10 text-[11px] uppercase tracking-[0.25em] ${tab === t ? 'border-b-2 border-white text-white' : 'text-zinc-500'}`} data-testid={`bf-tab-${t.replace(/ /g, '-')}`}>{t}</button>)}
      </div>
      <div className="mt-8">
        {!profiles.length && !['setup', 'sources', 'booking'].includes(tab) && <p className="text-zinc-400" data-testid="bf-empty">Create your first search profile under Setup to start finding buyers.</p>}
        {tab === 'dashboard' && pid && <Dashboard s={stats} />}
        {tab === 'leads' && pid && (
          <div data-testid="bf-leads">
            <div className="flex flex-wrap gap-2 mb-4">
              <div className="relative w-full sm:w-72"><Search size={14} className="absolute left-3 top-3.5 text-zinc-500" /><input value={filters.q} onChange={(e) => setFilters({ ...filters, q: e.target.value })} placeholder="Search leads…" className={`${inp} pl-9`} data-testid="bf-search" /></div>
              {[['tier', ['hot', 'warm', 'potential', 'low']], ['platform', sources.map((s) => s.id).concat(['linkedin', 'facebook', 'instagram', 'tiktok', 'other'])], ['status', ['new', 'contacted', 'replied', 'meeting', 'proposal', 'won', 'lost']]].map(([k, opts]) => (
                <select key={k} value={filters[k]} onChange={(e) => setFilters({ ...filters, [k]: e.target.value })} className={`${inp} w-40`} data-testid={`bf-filter-${k}`}><option value="">All {k}s</option>{opts.map((o) => <option key={o}>{o}</option>)}</select>
              ))}
            </div>
            <p className="text-xs text-zinc-500 mb-2" data-testid="bf-leads-total">{leads.total} leads</p>
            {leads.leads.map((l) => <LeadRow key={l.lead_id} l={l} onOpen={openLead} />)}
          </div>
        )}
        {tab === 'add a post' && <ManualAdd profileId={pid} onQueued={load} />}
        {tab === 'setup' && (
          <div className="space-y-6">
            {profiles.length > 0 && <button type="button" className={btn} onClick={() => setPid('')} data-testid="bf-new-profile">New profile</button>}
            <ProfileForm profile={profile} sources={sources} onSaved={(p) => { loadProfiles(); setPid(p.profile_id); }} />
          </div>
        )}
        {tab === 'sources' && <SourcesPanel sources={sources} />}
        {tab === 'booking' && <BookingSettings />}
      </div>
      {open && (
        <div className="fixed inset-0 z-[80] bg-black/70 flex justify-end" onClick={() => setOpen(null)} data-testid="bf-lead-drawer">
          <div className="w-full max-w-2xl h-full overflow-y-auto bg-black border-l border-white/15 p-8" onClick={(e) => e.stopPropagation()}>
            <button type="button" onClick={() => setOpen(null)} className="float-right" aria-label="Close" data-testid="bf-drawer-close"><X className="w-5 h-5" /></button>
            <LeadDetail key={open.lead_id + (open.updated_at || '')} lead={open} onChange={() => { openLead(open.lead_id); load(); }} />
          </div>
        </div>
      )}
    </Shell>
  );
}
