import React, { useCallback, useEffect, useState } from 'react';
import { toast } from 'sonner';
import { Bell, ExternalLink, Mail } from 'lucide-react';
import { call } from '../gm/common';

const usd = (n) => `$${Number(n || 0).toLocaleString()}`;
const sel = 'bg-black border border-white/20 h-8 px-2 text-xs w-full';

const Card = ({ l, stages, onMove, onRemove }) => (
  <div draggable onDragStart={(e) => { e.dataTransfer.setData('text/plain', l.lead_id); e.dataTransfer.effectAllowed = 'move'; }}
    className="border border-white/15 p-2.5 space-y-2 bg-black min-w-0 cursor-grab active:cursor-grabbing active:opacity-60 transition-opacity" data-testid={`buyers-card-${l.lead_id}`}>
    <div className="flex items-start justify-between gap-2">
      <p className="text-sm text-white leading-snug break-words min-w-0">{l.company || l.full_name || l.author || 'Buyer'}</p>
      <span className={`text-xs font-bold px-1.5 ${l.tier === 'hot' ? 'bg-white text-black' : 'border border-white/30'}`}>{l.score}</span>
    </div>
    <p className="text-xs text-zinc-400 line-clamp-2">{l.requested}</p>
    <div className="flex flex-wrap gap-2 text-[11px] text-zinc-500">
      {l.value_usd ? <span>{usd(l.value_usd)}</span> : null}
      {l.follow_up_due && <span className="text-white flex items-center gap-1" data-testid={`buyers-followup-due-${l.lead_id}`}><Bell className="w-3 h-3" />Follow-up due</span>}
      {l.unread_replies > 0 && <span className="text-white flex items-center gap-1" data-testid={`buyers-replies-${l.lead_id}`}><Mail className="w-3 h-3" />{l.unread_replies} new repl{l.unread_replies > 1 ? 'ies' : 'y'}</span>}
    </div>
    <select value={l.status} onChange={(e) => onMove(l.lead_id, e.target.value)} className={sel} data-testid={`buyers-stage-${l.lead_id}`}>{stages.map((s) => <option key={s}>{s}</option>)}</select>
    <div className="flex justify-between text-[11px]">
      <a href={`/services/buyer-finder?lead=${l.lead_id}`} className="underline flex items-center gap-1" data-testid={`buyers-open-${l.lead_id}`}><ExternalLink className="w-3 h-3" />Open lead</a>
      <button type="button" onClick={() => onRemove(l.lead_id)} className="text-zinc-500 hover:text-white" data-testid={`buyers-remove-${l.lead_id}`}>Remove</button>
    </div>
  </div>
);

export const BuyersBoard = () => {
  const [d, setD] = useState(null);
  const [over, setOver] = useState(null);
  const load = useCallback(() => call('/buyer-finder/deal-room').then(setD).catch((e) => toast.error(e.message)), []);
  useEffect(() => { load(); }, [load]);
  if (!d) return null;
  const move = (id, status) => {
    const lead = d.leads.find((x) => x.lead_id === id);
    if (!lead || lead.status === status) return;
    setD({ ...d, leads: d.leads.map((x) => (x.lead_id === id ? { ...x, status } : x)) });
    call(`/buyer-finder/leads/${id}`, 'PATCH', { status }).then(load).catch((e) => { toast.error(e.message); load(); });
  };
  const remove = (id) => call(`/buyer-finder/leads/${id}/deal-room`, 'DELETE').then(load);
  return (
    <div data-testid="buyers-board">
      <p className="text-sm text-zinc-400 mb-6">Buyer leads you sent from the AI Buyer Finder. Drag cards between stages (or use the stage menu); follow-ups and new replies show on each card.</p>
      {!d.leads.length && <p className="text-zinc-500" data-testid="buyers-empty">No buyers yet — open a lead in the AI Buyer Finder and click “Send to Deal Room”.</p>}
      <div className="grid grid-flow-col auto-cols-[13rem] lg:grid-flow-row lg:grid-cols-7 gap-2 overflow-x-auto lg:overflow-visible pb-4">
        {d.stages.map((s) => (
          <div key={s} className={`space-y-2 min-w-0 min-h-[12rem] p-1 transition-colors ${over === s ? 'bg-white/10 outline outline-1 outline-white/40' : ''}`} data-testid={`buyers-col-${s}`}
            onDragOver={(e) => { e.preventDefault(); setOver(s); }} onDragLeave={() => setOver((c) => (c === s ? null : c))}
            onDrop={(e) => { e.preventDefault(); setOver(null); move(e.dataTransfer.getData('text/plain'), s); }}>
            <div className="border-b border-white/20 pb-2">
              <p className="text-[10px] uppercase tracking-[0.2em] text-zinc-400 truncate">{s}</p>
              <p className="font-mono text-[11px] text-zinc-500 truncate" data-testid={`buyers-total-${s}`}>{d.totals[s].count} · {usd(d.totals[s].value)}</p>
            </div>
            {d.leads.filter((l) => l.status === s).map((l) => <Card key={l.lead_id} l={l} stages={d.stages} onMove={move} onRemove={remove} />)}
          </div>
        ))}
      </div>
    </div>
  );
};
