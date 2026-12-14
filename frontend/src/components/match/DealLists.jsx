import React, { useEffect, useState } from 'react';
import { toast } from 'sonner';
import { Trash2 } from 'lucide-react';
import { call } from './api';

const Note = ({ p, onSaved }) => {
  const [t, setT] = useState(p.note || '');
  const [dirty, setDirty] = useState(false);
  const save = () => call(`/crm/notes/${p.provider_id}`, 'PUT', { text: t }).then(() => { setDirty(false); toast.success('Note saved'); onSaved(); }).catch((e) => toast.error(e.message));
  return (
    <div className="flex gap-2 mt-2">
      <textarea value={t} onChange={(e) => { setT(e.target.value); setDirty(true); }} rows={2} placeholder="Notes (only your team sees these)"
        className="flex-1 bg-black border border-white/15 p-2 text-xs" data-testid={`deal-note-${p.provider_id}`} />
      {dirty && <button type="button" onClick={save} className="border border-white px-3 text-[10px] uppercase" data-testid={`deal-note-save-${p.provider_id}`}>Save</button>}
    </div>
  );
};

export const DealLists = ({ lists, reload, stages }) => {
  const [name, setName] = useState('');
  const create = async () => { try { await call('/crm/lists', 'POST', { name }); setName(''); reload(); } catch (e) { toast.error(e.message); } };
  const toPipeline = (p) => call(`/crm/pipeline/${p.provider_id}`, 'PUT', { stage: stages[0] }).then(() => toast.success(`${p.name} added to pipeline`)).catch((e) => toast.error(e.message));
  return (
    <div className="space-y-6" data-testid="deal-lists">
      <div className="flex gap-2 max-w-md">
        <input value={name} onChange={(e) => setName(e.target.value)} placeholder="New list name (e.g. Lagos fintech VCs)" className="flex-1 bg-black border border-white/20 h-9 px-2 text-xs" data-testid="deal-list-name" />
        <button type="button" disabled={!name.trim()} onClick={create} className="bg-white text-black px-4 text-[11px] uppercase tracking-[0.2em] font-semibold disabled:opacity-30" data-testid="deal-list-create">Create</button>
      </div>
      {lists.length === 0 && <p className="text-sm text-zinc-500" data-testid="deal-lists-empty">No lists yet. Create one, then add providers from Search.</p>}
      {lists.map((l) => (
        <section key={l.list_id} className="border border-white/10 p-4" data-testid={`deal-list-${l.list_id}`}>
          <div className="flex items-center gap-3">
            <h3 className="font-semibold">{l.name}</h3><span className="font-mono text-xs text-zinc-500">{l.providers.length}</span>
            <button type="button" onClick={() => window.confirm(`Delete list "${l.name}"?`) && call(`/crm/lists/${l.list_id}`, 'DELETE').then(reload)} className="ml-auto text-zinc-500" aria-label="Delete list" data-testid={`deal-list-delete-${l.list_id}`}><Trash2 size={12} /></button>
          </div>
          <div className="mt-3 space-y-4">
            {l.providers.map((p) => (
              <div key={p.provider_id} className="text-xs" data-testid={`deal-list-item-${l.list_id}-${p.provider_id}`}>
                <div className="flex flex-wrap items-center gap-3">
                  <span className="text-sm text-white">{p.name}</span><span className="text-zinc-500">{p.category} · {p.hq_country || '—'}</span>
                  <button type="button" onClick={() => toPipeline(p)} className="ml-auto underline" data-testid={`deal-to-pipeline-${p.provider_id}`}>Add to pipeline</button>
                  <button type="button" onClick={() => call(`/crm/lists/${l.list_id}/items/${p.provider_id}`, 'DELETE').then(reload)} className="underline text-zinc-500">Remove</button>
                </div>
                <Note p={p} onSaved={reload} />
              </div>
            ))}
          </div>
        </section>
      ))}
    </div>
  );
};

export const DealPipeline = () => {
  const [d, setD] = useState(null);
  const load = () => call('/crm/pipeline').then(setD).catch((e) => toast.error(e.message));
  useEffect(() => { load(); }, []);
  const move = (deal, stage) => call(`/crm/pipeline/${deal.provider_id}`, 'PUT', { stage, amount_usd: deal.amount_usd || null }).then(load).catch((e) => toast.error(e.message));
  const setAmt = (deal, amount_usd) => call(`/crm/pipeline/${deal.provider_id}`, 'PUT', { stage: deal.stage, amount_usd }).then(load).catch((e) => toast.error(e.message));
  if (!d) return null;
  const grand = d.deals.filter((x) => !['Passed'].includes(x.stage)).reduce((n, x) => n + (x.amount_usd || 0), 0);
  return (
    <>
    <p className="font-mono text-xs text-zinc-400 mb-3" data-testid="deal-pipeline-total">Open pipeline value: ${grand.toLocaleString('en-US')} · scroll sideways for all 7 stages →</p>
    <div className="flex gap-3 overflow-x-auto pb-2" data-testid="deal-pipeline">
      {d.stages.map((s) => {
        const items = d.deals.filter((x) => x.stage === s);
        const total = items.reduce((n, x) => n + (x.amount_usd || 0), 0);
        return (
          <div key={s} className="min-w-[200px] flex-1 border border-white/10" data-testid={`deal-stage-${s.replace(/\s/g, '-')}`}>
            <p className="px-3 py-2 border-b border-white/10 text-[10px] uppercase tracking-[0.25em] text-zinc-400 flex justify-between"><span>{s}</span><span className="font-mono">{items.length}</span></p>
            <p className="px-3 py-1 border-b border-white/10 font-mono text-xs text-white" data-testid={`deal-stage-total-${s.replace(/\s/g, '-')}`}>{total ? `$${total.toLocaleString('en-US')}` : '$0'}</p>
            <div className="p-2 space-y-2">
              {items.map((x) => (
                <div key={x.provider_id} className="border border-white/15 p-2 text-xs" data-testid={`deal-card-${x.provider_id}`}>
                  <p className="text-white">{x.provider}</p><p className="text-zinc-500">{x.category}</p>
                  <input type="number" min="0" defaultValue={x.amount_usd || ''} placeholder="Amount $" onBlur={(e) => { const v = e.target.value ? Number(e.target.value) : null; if (v !== (x.amount_usd || null)) setAmt(x, v); }}
                    className="mt-2 w-full bg-black border border-white/20 h-7 px-1 font-mono" data-testid={`deal-amount-${x.provider_id}`} />
                  <select value={x.stage} onChange={(e) => move(x, e.target.value)} className="mt-2 w-full bg-black border border-white/20 h-7" data-testid={`deal-move-${x.provider_id}`}>
                    {d.stages.map((o) => <option key={o}>{o}</option>)}
                  </select>
                </div>
              ))}
            </div>
          </div>
        );
      })}
    </div>
    </>
  );
};
