import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { toast } from 'sonner';
import { Bot, Download, Mail, MessageSquare, Mic, Play } from 'lucide-react';
import { Chat } from './Chat';
import { Textarea } from '../ui/textarea';
import { API, call, amountLine, ROLE_LABEL, STATUS_LABEL } from './api';

const fmtSlot = (s) => new Date(s).toLocaleString('en-US', { timeZone: 'America/New_York', weekday: 'short', month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' }) + ' ET';

const Party = ({ p }) => (
  <div className="min-w-0">
    <p className="text-[10px] uppercase tracking-[0.3em] text-zinc-500">{ROLE_LABEL[p.role]}</p>
    <p className="font-semibold break-words">{p.name}</p>
    <p className="text-xs text-zinc-500 font-mono">{amountLine(p)}</p>
  </div>
);

const FeatureForm = ({ m, onDone }) => {
  const [format, setFormat] = useState('live');
  const [note, setNote] = useState('');
  const submit = async () => {
    try { await call(`/match/matches/${m.match_id}/feature`, 'POST', { format, note }); toast.success('Feature requested — we will email you once reviewed'); onDone(); } catch (e) { toast.error(e.message); }
  };
  const opt = (k, Icon, label, hint) => (
    <button type="button" onClick={() => setFormat(k)} data-testid={`feature-format-${k}`}
      className={`text-left p-3 border transition-colors ${format === k ? 'bg-white text-black border-white' : 'border-white/20 hover:border-white/60'}`}>
      <span className="flex items-center gap-2 text-sm font-semibold"><Icon className="w-4 h-4" />{label}</span>
      <span className={`block text-xs mt-1 ${format === k ? 'text-zinc-600' : 'text-zinc-500'}`}>{hint}</span>
    </button>
  );
  return (
    <div className="mt-4 space-y-3" data-testid={`feature-form-${m.match_id}`}>
      <div className="grid sm:grid-cols-2 gap-2">
        {opt('live', Mic, 'Live guest slot', 'Both of you join Alex & Sophie to record')}
        {opt('ai', Bot, 'AI hosts episode', 'Alex & Sophie present you both, no recording needed')}
      </div>
      <Textarea value={note} onChange={(e) => setNote(e.target.value)} maxLength={400} rows={2} placeholder="Anything the hosts should know (optional)" data-testid="feature-note-input" className="rounded-none bg-black border-white/20" />
      <button onClick={submit} data-testid="feature-submit-btn" className="bg-white text-black px-6 h-10 text-[11px] uppercase tracking-[0.25em] font-semibold hover:bg-zinc-200 transition-colors">Request podcast feature</button>
    </div>
  );
};

const SlotPicker = ({ m, slots, onDone }) => {
  const [slot, setSlot] = useState('');
  const book = async () => {
    try { await call(`/match/matches/${m.match_id}/book`, 'POST', { slot }); toast.success('Recording booked — confirmation sent to both of you'); onDone(); } catch (e) { toast.error(e.message); onDone(); }
  };
  return (
    <div className="mt-4 flex flex-wrap gap-2 items-center" data-testid={`slot-picker-${m.match_id}`}>
      <select value={slot} onChange={(e) => setSlot(e.target.value)} data-testid="slot-select" className="bg-black border border-white/30 h-10 px-3 text-sm font-mono">
        <option value="">Choose a recording time</option>
        {slots.map((s) => <option key={s} value={s}>{fmtSlot(s)}</option>)}
      </select>
      <button disabled={!slot} onClick={book} data-testid="slot-book-btn" className="bg-white text-black px-6 h-10 text-[11px] uppercase tracking-[0.25em] font-semibold hover:bg-zinc-200 disabled:opacity-40 transition-colors">Book slot</button>
    </div>
  );
};

const ClipActions = ({ m }) => {
  const btn = 'inline-flex items-center gap-2 border border-white/30 px-3 h-9 text-[11px] uppercase tracking-[0.2em] hover:bg-white hover:text-black transition-colors';
  if (m.clip_status === 'processing') return <p className="mt-3 text-xs text-zinc-400" data-testid="match-clip-processing">Your vertical clip is being cut — check back in a few minutes.</p>;
  if (m.clip_status !== 'ready') return null;
  const url = `${window.location.origin}/episode/${m.episode_id}`;
  const enc = encodeURIComponent;
  return (
    <div className="mt-3 flex flex-wrap gap-2" data-testid="match-clip-actions">
      <a className={btn} href={`${API}/public/clips/${m.episode_id}.mp4?download=true`} data-testid="match-clip-download"><Download className="w-3.5 h-3.5" />Download clip</a>
      <a className={btn} target="_blank" rel="noreferrer" href={`https://twitter.com/intent/tweet?text=${enc(`We're on THE WALL STREET INTELLIGENCE Showcase`)}&url=${enc(url)}`} data-testid="match-clip-share-x">Share on X</a>
      <a className={btn} target="_blank" rel="noreferrer" href={`https://www.linkedin.com/sharing/share-offsite/?url=${enc(url)}`} data-testid="match-clip-share-linkedin">LinkedIn</a>
      {m.shorts_url && <a className={btn} target="_blank" rel="noreferrer" href={m.shorts_url} data-testid="match-clip-shorts">YouTube Short</a>}
    </div>
  );
};

const MatchRow = ({ m, slots, reload }) => {
  const [open, setOpen] = useState(false);
  const [chat, setChat] = useState(false);
  const [unread, setUnread] = useState(m.unread || 0);
  React.useEffect(() => { setUnread(m.unread || 0); }, [m.unread]);
  const markRead = React.useCallback(() => { setUnread(0); if (m.unread) reload(); }, [m.unread, reload]);
  return (
    <div className="border border-white/15 p-5" data-testid={`match-row-${m.match_id}`}>
      <div className="flex flex-col sm:flex-row sm:items-center gap-4">
        <div className="flex items-center justify-between sm:contents">
          <span className="font-mono text-2xl font-bold sm:w-16 sm:order-1" data-testid="match-score">{m.score}%</span>
          <span className={`sm:order-3 text-[10px] uppercase tracking-[0.2em] px-2 py-1 ${m.status === 'episode_live' || m.status === 'booked' ? 'bg-white text-black' : 'border border-white/30 text-zinc-300'}`} data-testid="match-status">{STATUS_LABEL[m.status]}</span>
        </div>
        <div className="sm:order-2 flex-1 grid grid-cols-1 sm:grid-cols-2 gap-4 min-w-0"><Party p={m.company} /><Party p={m.partner} /></div>
      </div>
      {m.contact_email && <a href={`mailto:${m.contact_email}`} className="mt-3 flex w-fit items-center gap-2 text-xs text-zinc-400 hover:text-white" data-testid="match-contact"><Mail className="w-3.5 h-3.5" />{m.contact_email}</a>}
      {m.status === 'booked' && <p className="mt-3 text-sm font-mono" data-testid="match-slot">Recording {fmtSlot(m.slot)}</p>}
      {m.status === 'episode_live' && <Link to={`/episode/${m.episode_id}`} className="mt-3 inline-flex items-center gap-2 text-sm underline" data-testid="match-episode-link"><Play className="w-4 h-4" />Play your Showcase episode</Link>}
      {m.status === 'episode_live' && <ClipActions m={m} />}
      {m.error && <p className="mt-3 text-xs text-zinc-400">{m.error}</p>}
      <button onClick={() => setChat(!chat)} data-testid="match-chat-toggle" className="mt-4 flex items-center gap-2 text-[11px] uppercase tracking-[0.25em] text-zinc-300 hover:text-white">
        <MessageSquare className="w-4 h-4" />{chat ? 'Hide messages' : 'Messages'}
        {unread > 0 && !chat && <span className="bg-white text-black font-mono text-[10px] px-1.5" data-testid="match-unread">{unread}</span>}
      </button>
      {chat && <Chat matchId={m.match_id} onRead={markRead} />}
      {['matched', 'declined'].includes(m.status) && (open ? <FeatureForm m={m} onDone={reload} /> : (
        <button onClick={() => setOpen(true)} data-testid="match-feature-btn" className="mt-4 block border border-white/40 px-5 h-10 text-[11px] uppercase tracking-[0.25em] hover:bg-white hover:text-black transition-colors">Get featured on the podcast</button>
      ))}
      {m.status === 'approved' && m.format === 'live' && <SlotPicker m={m} slots={slots} onDone={reload} />}
    </div>
  );
};

export const Matches = ({ matches, slots, reload }) => (
  !matches.length
    ? <p className="text-zinc-500 py-16" data-testid="matches-empty">No matches yet. Say “Interested” in Discover — when they say yes too, you match.</p>
    : <div className="space-y-3" data-testid="matches-list">{matches.map((m) => <MatchRow key={m.match_id} m={m} slots={slots} reload={reload} />)}</div>
);
