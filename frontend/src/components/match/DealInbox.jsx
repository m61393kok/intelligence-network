import React, { useCallback, useEffect, useState } from 'react';
import { toast } from 'sonner';
import { Loader2, Mail, CalendarDays, CornerDownLeft } from 'lucide-react';
import { call } from './api';

const ICON = { email_out: Mail, reply_in: CornerDownLeft, meeting: CalendarDays };
const LABEL = { email_out: 'You sent', reply_in: 'Investor replied', meeting: 'Meeting' };

const Summary = ({ m, pid, reload }) => {
  if (m.summary_status === 'pending') return <p className="mt-2 text-zinc-500 flex items-center gap-1"><Loader2 className="w-3 h-3 animate-spin" />Alex is reading this reply…</p>;
  if (m.summary_status !== 'ready') {
    return <button type="button" onClick={() => call(`/crm/messages/${m.message_id}/summarize`, 'POST').then(reload).catch((e) => toast.error(e.message))} className="mt-2 underline text-zinc-400" data-testid={`inbox-summarize-${m.message_id}`}>Summarise with Alex</button>;
  }
  const move = () => call(`/crm/pipeline/${pid}`, 'PUT', { stage: m.suggested_stage }).then(() => toast.success(`Deal moved to ${m.suggested_stage}`)).catch((e) => toast.error(e.message));
  return (
    <div className="mt-3 border-t border-white/10 pt-2 space-y-1" data-testid={`inbox-summary-${m.message_id}`}>
      <p className="text-[10px] uppercase tracking-[0.25em] text-zinc-500">Alex's read · {m.sentiment}</p>
      <p className="text-zinc-200">{m.summary}</p>
      {m.next_step && <p className="text-white"><span className="text-zinc-500">Next step: </span>{m.next_step}</p>}
      {m.suggested_stage && <button type="button" onClick={move} className="underline text-zinc-300" data-testid={`inbox-move-stage-${m.message_id}`}>Move deal to {m.suggested_stage}</button>}
    </div>
  );
};

const Thread = ({ pid, name, onChanged }) => {
  const [msgs, setMsgs] = useState(null);
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const load = useCallback(() => call(`/crm/conversations/${pid}`).then((d) => setMsgs(d.messages)).catch((e) => toast.error(e.message)), [pid]);
  useEffect(() => { load(); }, [load]);
  const pending = (msgs || []).some((m) => m.summary_status === 'pending');
  useEffect(() => { if (!pending) return undefined; const t = setTimeout(load, 4000); return () => clearTimeout(t); }, [pending, msgs, load]);
  const log = async () => {
    setBusy(true);
    try {
      const d = await call(`/crm/conversations/${pid}/replies`, 'POST', { text });
      toast.success(d.sequences_stopped ? 'Reply logged — follow-up emails stopped' : 'Reply logged');
      setText(''); load(); onChanged();
    } catch (e) { toast.error(e.message); } finally { setBusy(false); }
  };
  if (!msgs) return <Loader2 className="w-5 h-5 animate-spin" />;
  return (
    <div data-testid={`inbox-thread-${pid}`}>
      <h3 className="text-lg font-semibold">{name}</h3>
      <div className="mt-4 space-y-3 max-h-[28rem] overflow-y-auto pr-2">
        {msgs.length === 0 && <p className="text-xs text-zinc-500">No activity yet.</p>}
        {msgs.map((m) => {
          const Icon = ICON[m.kind] || Mail;
          return (
            <div key={m.message_id} className={`border p-3 text-xs ${m.kind === 'reply_in' ? 'border-white/40 ml-8' : 'border-white/10 mr-8'}`} data-testid={`inbox-msg-${m.message_id}`}>
              <p className="flex items-center gap-2 text-zinc-500"><Icon size={11} />{LABEL[m.kind]} · {new Date(m.at).toLocaleString()}{m.sequence ? ` · ${m.sequence} #${m.step + 1}` : ''}</p>
              {m.subject && <p className="text-white mt-1">{m.subject}</p>}
              {m.body && <p className="text-zinc-300 mt-1 whitespace-pre-wrap">{m.body}</p>}
              {m.kind === 'reply_in' && <Summary m={m} pid={pid} reload={load} />}
            </div>
          );
        })}
      </div>
      <div className="mt-4 border-t border-white/10 pt-3">
        <textarea value={text} onChange={(e) => setText(e.target.value)} rows={3} placeholder="Paste the investor's reply from your email to keep the conversation here"
          className="w-full bg-black border border-white/20 p-2 text-xs" data-testid="inbox-reply-text" />
        <button type="button" disabled={!text.trim() || busy} onClick={log} className="mt-2 bg-white text-black px-4 h-9 text-[11px] uppercase tracking-[0.2em] font-semibold disabled:opacity-30" data-testid="inbox-reply-log">Log reply</button>
      </div>
    </div>
  );
};

export const DealInbox = () => {
  const [rows, setRows] = useState(null);
  const [approved, setApproved] = useState([]);
  const [sel, setSel] = useState(null);
  const load = useCallback(() => Promise.all([call('/crm/conversations'), call('/vault/matches')]).then(([c, v]) => {
    setRows(c.conversations); setApproved(v.matches.filter((x) => x.intro_status === 'approved'));
  }).catch((e) => toast.error(e.message)), []);
  useEffect(() => { load(); }, [load]);
  if (!rows) return <Loader2 className="w-5 h-5 animate-spin" />;
  const known = new Set(rows.map((r) => r.provider_id));
  const all = [...rows, ...approved.filter((a) => !known.has(a.provider_id)).map((a) => ({ provider_id: a.provider_id, provider: a.name, count: 0, replies: 0 }))];
  const current = all.find((r) => r.provider_id === sel);
  return (
    <div className="grid lg:grid-cols-[18rem_1fr] gap-6" data-testid="deal-inbox">
      <aside className="border border-white/10 divide-y divide-white/10">
        <p className="px-3 py-2 text-[10px] text-zinc-500">Replies land in your own email inbox. Paste them here to track each conversation.</p>
        {all.length === 0 && <p className="p-4 text-xs text-zinc-500" data-testid="inbox-empty">Conversations appear once an introduction is approved.</p>}
        {all.map((r) => (
          <button key={r.provider_id} type="button" onClick={() => setSel(r.provider_id)} data-testid={`inbox-conv-${r.provider_id}`}
            className={`w-full text-left px-3 py-3 text-xs transition-colors ${sel === r.provider_id ? 'bg-white/10' : 'hover:bg-white/5'}`}>
            <span className="flex justify-between"><span className="text-white">{r.provider}</span>{r.replies > 0 && <span className="font-mono">{r.replies} repl{r.replies === 1 ? 'y' : 'ies'}</span>}</span>
            <span className="block text-zinc-500 truncate mt-0.5">{r.last_at ? `${new Date(r.last_at).toLocaleDateString()} · ${r.last_text || ''}` : 'No activity yet'}</span>
          </button>
        ))}
      </aside>
      <div>{current ? <Thread key={current.provider_id} pid={current.provider_id} name={current.provider} onChanged={load} /> : <p className="text-sm text-zinc-500">Pick a conversation.</p>}</div>
    </div>
  );
};
