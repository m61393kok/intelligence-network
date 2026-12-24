import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { Megaphone, MessageSquare, Play, Send, Trash2 } from 'lucide-react';
import { useAuth } from '../../App';
import { call } from '../gm/common';

const BASE = process.env.REACT_APP_BACKEND_URL;

export const LiveChat = () => {
  const { user, login } = useAuth();
  const [msgs, setMsgs] = useState([]);
  const [text, setText] = useState('');
  const [err, setErr] = useState('');
  const [pins, setPins] = useState([]);
  useEffect(() => { const f = () => fetch(`${BASE}/api/public/live/shoutouts`).then((r) => r.json()).then((d) => setPins(d.shoutouts || [])).catch(() => {}); f(); const id = setInterval(f, 60000); return () => clearInterval(id); }, []);
  const box = useRef(null);
  const last = useRef('');
  const poll = useCallback(() => fetch(`${BASE}/api/public/live/chat${last.current ? `?after=${encodeURIComponent(last.current)}` : ''}`, { credentials: 'include' }).then((r) => r.json()).then((d) => {
    if (!d.messages?.length) return;
    last.current = d.messages[d.messages.length - 1].at;
    setMsgs((m) => { const ids = new Set(m.map((x) => x.msg_id)); return [...m, ...d.messages.filter((x) => !ids.has(x.msg_id))].slice(-150); });
  }).catch(() => {}), []);
  useEffect(() => { poll(); const id = setInterval(poll, 3000); return () => clearInterval(id); }, [poll]);
  useEffect(() => { const b = box.current; if (b) b.scrollTop = b.scrollHeight; }, [msgs]);
  const send = (e) => {
    e.preventDefault();
    if (!text.trim()) return;
    call('/live/chat', 'POST', { text }).then((m) => { setText(''); setErr(''); last.current = m.at; setMsgs((x) => [...x, m]); }).catch((e2) => setErr(e2.message));
  };
  const shout = (id) => call(`/live/chat/${id}/shoutout`, 'POST').then((r) => setMsgs((x) => x.map((m) => (m.msg_id === id ? { ...m, shoutout: r.shoutout } : m)))).catch((e2) => setErr(e2.message));
  const remove = (id) => call(`/live/chat/${id}`, 'DELETE').then(() => setMsgs((x) => x.filter((m) => m.msg_id !== id)));
  return (
    <aside className="border border-white/15 bg-zinc-950 flex flex-col h-[32rem] lg:h-auto lg:min-h-[32rem]" data-testid="live-chat">
      <div className="h-11 px-4 flex items-center gap-2 border-b border-white/10 text-[11px] uppercase tracking-[0.3em]"><MessageSquare className="w-3.5 h-3.5" />Live chat</div>
      {pins.length > 0 && (
        <div className="border-b border-white/10 px-4 py-3 space-y-2 bg-white/[0.03]" data-testid="live-chat-pins">
          <p className="text-[9px] uppercase tracking-[0.3em] text-zinc-500">Answered on air</p>
          {pins.map((p) => (
            <Link key={p.msg_id} to={`/live/question/${p.msg_id}`} className="flex gap-2 items-start text-xs group" data-testid={`live-chat-pin-${p.msg_id}`}>
              <Play className="w-3 h-3 mt-0.5 shrink-0" />
              <span className="min-w-0"><span className="font-semibold">{p.name}:</span> <span className="text-zinc-300">{p.text}</span><span className="block text-[10px] text-zinc-500 group-hover:text-white truncate">{p.episode_title}</span></span>
            </Link>
          ))}
        </div>
      )}
      <div ref={box} className="flex-1 overflow-y-auto p-4 space-y-3 text-sm" data-testid="live-chat-messages">
        {!msgs.length && <p className="text-zinc-500 text-xs">No messages yet — say hello to Alex, Sophie and everyone watching.</p>}
        {msgs.map((m) => (
          <div key={m.msg_id} className="group flex gap-2 items-start" data-testid={`live-chat-msg-${m.msg_id}`}>
            {m.picture ? <img src={m.picture} alt="" className="w-6 h-6 rounded-full grayscale shrink-0" /> : <span className="w-6 h-6 rounded-full bg-white/10 shrink-0" />}
            <p className="flex-1 min-w-0 break-words"><span className="font-semibold text-white">{m.name}</span>{m.host && <span className="ml-1 text-[9px] uppercase tracking-[0.2em] bg-white text-black px-1">WST</span>} <span className="text-zinc-300">{m.text}</span>{(m.shoutout === 'picked' || m.shoutout === 'read' || (m.shoutout === 'suggested' && user?.is_admin)) && <span className="block text-[9px] uppercase tracking-[0.2em] text-zinc-500 mt-0.5" data-testid={`live-chat-shoutout-tag-${m.msg_id}`}>{m.shoutout === 'read' ? 'Read on air by Alex & Sophie' : m.shoutout === 'suggested' ? 'AI suggestion — tap the megaphone to approve' : 'Picked for the next morning briefing'}</span>}</p>
            {user?.is_admin && m.shoutout !== 'read' && <button type="button" onClick={() => shout(m.msg_id)} className={`${m.shoutout === 'picked' || m.shoutout === 'suggested' ? 'text-white' : 'opacity-0 group-hover:opacity-100 text-zinc-500'} hover:text-white`} aria-label="Pick for morning briefing" title="Pick for the morning briefing" data-testid={`live-chat-shoutout-${m.msg_id}`}><Megaphone className="w-3 h-3" /></button>}
            {user?.is_admin && <button type="button" onClick={() => remove(m.msg_id)} className="opacity-0 group-hover:opacity-100 text-zinc-500 hover:text-white" aria-label="Delete message" data-testid={`live-chat-delete-${m.msg_id}`}><Trash2 className="w-3 h-3" /></button>}
          </div>
        ))}
      </div>
      {err && <p className="px-4 text-xs text-zinc-400" data-testid="live-chat-error">{err}</p>}
      {user ? (
        <form onSubmit={send} className="border-t border-white/10 p-3 flex gap-2">
          <input value={text} onChange={(e) => setText(e.target.value)} maxLength={300} placeholder="Say something…" className="flex-1 bg-black border border-white/20 h-10 px-3 text-sm focus:border-white outline-none" data-testid="live-chat-input" />
          <button type="submit" disabled={!text.trim()} className="bg-white text-black w-10 h-10 flex items-center justify-center disabled:opacity-40" aria-label="Send" data-testid="live-chat-send"><Send className="w-4 h-4" /></button>
        </form>
      ) : (
        <button type="button" onClick={() => login('/live')} className="border-t border-white/10 h-12 text-[11px] uppercase tracking-[0.25em] hover:bg-white hover:text-black transition-colors" data-testid="live-chat-signin">Sign in to chat</button>
      )}
    </aside>
  );
};
