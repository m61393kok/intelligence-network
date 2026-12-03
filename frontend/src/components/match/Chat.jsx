import React, { useCallback, useEffect, useRef, useState } from 'react';
import { toast } from 'sonner';
import { Send } from 'lucide-react';
import { call } from './api';

const fmt = (d) => new Date(d).toLocaleString('en-US', { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' });

export const Chat = ({ matchId, onRead }) => {
  const [msgs, setMsgs] = useState([]);
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const endRef = useRef(null);
  const load = useCallback(() => call(`/match/matches/${matchId}/messages`).then((d) => setMsgs(d.messages)).catch(() => {}), [matchId]);

  useEffect(() => {
    load().then(onRead);
    const t = setInterval(load, 5000);
    return () => clearInterval(t);
  }, [load, onRead]);
  useEffect(() => { endRef.current?.scrollIntoView({ block: 'nearest' }); }, [msgs.length]);

  const send = async (e) => {
    e.preventDefault();
    if (!text.trim()) return;
    setBusy(true);
    try { const m = await call(`/match/matches/${matchId}/messages`, 'POST', { body: text }); setMsgs((p) => [...p, m]); setText(''); } catch (err) { toast.error(err.message); } finally { setBusy(false); }
  };

  return (
    <div className="mt-4 border border-white/10" data-testid={`chat-${matchId}`}>
      <div className="max-h-72 overflow-y-auto p-4 space-y-3" data-testid="chat-messages">
        {!msgs.length && <p className="text-xs text-zinc-500" data-testid="chat-empty">No messages yet. Say hello and plan your episode together.</p>}
        {msgs.map((m) => (
          <div key={m.message_id} className={`flex ${m.mine ? 'justify-end' : 'justify-start'}`} data-testid={`chat-message-${m.message_id}`}>
            <div className={`max-w-[80%] px-3 py-2 text-sm ${m.mine ? 'bg-white text-black' : 'bg-zinc-900 text-white border border-white/10'}`}>
              <p className="whitespace-pre-wrap break-words">{m.body}</p>
              <p className={`text-[10px] mt-1 font-mono ${m.mine ? 'text-zinc-500' : 'text-zinc-500'}`}>{m.mine ? 'You' : m.sender_name} · {fmt(m.created_at)}</p>
            </div>
          </div>
        ))}
        <div ref={endRef} />
      </div>
      <form onSubmit={send} className="flex border-t border-white/10">
        <input value={text} onChange={(e) => setText(e.target.value)} maxLength={1000} placeholder="Write a message…" data-testid="chat-input"
          className="flex-1 bg-black px-4 h-11 text-sm outline-none placeholder:text-zinc-600" />
        <button disabled={busy || !text.trim()} data-testid="chat-send-btn" className="px-4 bg-white text-black disabled:opacity-40 hover:bg-zinc-200 transition-colors"><Send className="w-4 h-4" /></button>
      </form>
    </div>
  );
};
