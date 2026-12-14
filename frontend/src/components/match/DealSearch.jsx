import React, { useCallback, useEffect, useState } from 'react';
import { toast } from 'sonner';
import { Loader2, Search, Bookmark, Trash2, Plus } from 'lucide-react';
import { call, money } from './api';

const EMPTY = { q: '', categories: [], industries: [], continents: [], country: '', city: '', amount_usd: '', stage: '' };
const Chips = ({ all, on, set, testid }) => (
  <div className="flex flex-wrap gap-1.5">
    {all.map((x) => (
      <button key={x} type="button" onClick={() => set(on.includes(x) ? on.filter((y) => y !== x) : [...on, x])} data-testid={`${testid}-${x}`}
        className={`px-2 py-1 text-[10px] uppercase tracking-[0.12em] border transition-colors ${on.includes(x) ? 'bg-white text-black border-white' : 'border-white/20 text-zinc-400 hover:text-white'}`}>{x}</button>
    ))}
  </div>
);

export const DealSearch = ({ lists, reloadLists }) => {
  const [opts, setOpts] = useState(null);
  const [f, setF] = useState(EMPTY);
  const [res, setRes] = useState(null);
  const [saved, setSaved] = useState([]);
  const [busy, setBusy] = useState(false);
  useEffect(() => { call('/vault/options').then(setOpts); call('/crm/saved-searches').then((d) => setSaved(d.items)).catch(() => {}); }, []);
  const body = (q) => ({ ...q, amount_usd: q.amount_usd ? Number(q.amount_usd) : null, stage: q.stage || null });
  const run = useCallback(async (q) => {
    setBusy(true);
    try { setRes(await call('/crm/search', 'POST', body(q))); } catch (e) { toast.error(e.message); } finally { setBusy(false); }
  }, []);
  useEffect(() => { run(EMPTY); }, [run]);
  const save = async () => {
    const name = window.prompt('Name this search');
    if (!name) return;
    try { const d = await call('/crm/saved-searches', 'POST', { name, query: body(f) }); setSaved([d, ...saved]); toast.success('Search saved'); } catch (e) { toast.error(e.message); }
  };
  const add = async (listId, p) => {
    try { await call(`/crm/lists/${listId}/items/${p.provider_id}`, 'POST'); toast.success(`Added ${p.name}`); reloadLists(); } catch (e) { toast.error(e.message); }
  };
  if (!opts) return <Loader2 className="w-5 h-5 animate-spin" />;
  return (
    <div className="grid lg:grid-cols-[18rem_1fr] gap-6" data-testid="deal-search">
      <aside className="space-y-4 text-xs">
        <input value={f.q} onChange={(e) => setF({ ...f, q: e.target.value })} placeholder="Firm name or keyword" className="w-full bg-black border border-white/20 h-9 px-2" data-testid="deal-search-q" />
        <div><p className="text-[10px] uppercase tracking-[0.3em] text-zinc-500 mb-2">Category</p><Chips all={opts.categories} on={f.categories} set={(v) => setF({ ...f, categories: v })} testid="deal-search-cat" /></div>
        <div><p className="text-[10px] uppercase tracking-[0.3em] text-zinc-500 mb-2">Industry</p><Chips all={opts.industries} on={f.industries} set={(v) => setF({ ...f, industries: v })} testid="deal-search-ind" /></div>
        <div><p className="text-[10px] uppercase tracking-[0.3em] text-zinc-500 mb-2">Continent</p><Chips all={opts.continents} on={f.continents} set={(v) => setF({ ...f, continents: v })} testid="deal-search-cont" /></div>
        <div className="grid grid-cols-2 gap-2">
          <input value={f.country} onChange={(e) => setF({ ...f, country: e.target.value })} placeholder="Country" className="bg-black border border-white/20 h-9 px-2" data-testid="deal-search-country" />
          <input value={f.city} onChange={(e) => setF({ ...f, city: e.target.value })} placeholder="City" className="bg-black border border-white/20 h-9 px-2" data-testid="deal-search-city" />
        </div>
        <input type="number" value={f.amount_usd} onChange={(e) => setF({ ...f, amount_usd: e.target.value })} placeholder="Amount you're raising ($)" className="w-full bg-black border border-white/20 h-9 px-2 font-mono" data-testid="deal-search-amount" />
        <select value={f.stage} onChange={(e) => setF({ ...f, stage: e.target.value })} className="w-full bg-black border border-white/20 h-9 px-2" data-testid="deal-search-stage">
          <option value="">Any stage</option>{opts.stages.map((s) => <option key={s}>{s}</option>)}
        </select>
        <div className="flex gap-2">
          <button type="button" onClick={() => run(f)} className="flex-1 bg-white text-black h-9 uppercase tracking-[0.2em] text-[11px] font-semibold flex items-center justify-center gap-2" data-testid="deal-search-run"><Search size={12} />Search</button>
          <button type="button" onClick={save} className="border border-white/30 px-3" aria-label="Save search" data-testid="deal-search-save"><Bookmark size={12} /></button>
          <button type="button" onClick={() => { setF(EMPTY); run(EMPTY); }} className="border border-white/30 px-3 text-[10px]" data-testid="deal-search-reset">Reset</button>
        </div>
        {saved.length > 0 && (
          <div className="pt-2 border-t border-white/10 space-y-1" data-testid="deal-saved-searches">
            {saved.map((s) => (
              <div key={s.search_id} className="flex items-center gap-2">
                <button type="button" onClick={() => { const q = { ...EMPTY, ...s.query, amount_usd: s.query.amount_usd || '', stage: s.query.stage || '' }; setF(q); run(q); }} className="underline truncate" data-testid={`deal-saved-${s.search_id}`}>{s.name}</button>
                <button type="button" onClick={() => call(`/crm/saved-searches/${s.search_id}`, 'DELETE').then(() => setSaved(saved.filter((x) => x.search_id !== s.search_id)))} aria-label="Delete saved search" className="ml-auto text-zinc-500"><Trash2 size={11} /></button>
              </div>
            ))}
          </div>
        )}
      </aside>
      <div>
        <p className="font-mono text-xs text-zinc-500 mb-3" data-testid="deal-search-total">{busy ? 'Searching…' : `${res?.total ?? 0} capital providers`}</p>
        <div className="border border-white/10 divide-y divide-white/10">
          {(res?.results || []).map((p) => (
            <div key={p.provider_id} className="p-4 flex flex-wrap items-center gap-3 text-xs" data-testid={`deal-result-${p.provider_id}`}>
              <span className="font-mono text-lg w-10">{p.score}</span>
              <div className="min-w-0 flex-1">
                <p className="text-sm text-white font-semibold">{p.name}</p>
                <p className="text-zinc-500">{p.category} · {p.hq_city || '—'}, {p.hq_country || '—'} · {p.check_min_usd || p.check_max_usd ? `${money(p.check_min_usd)}–${money(p.check_max_usd)}` : 'check size n/a'}</p>
                <p className="text-zinc-600 truncate">{(p.industries || []).join(', ')}</p>
              </div>
              {p.intro_status && <span className="text-[10px] uppercase tracking-[0.2em] text-zinc-400">Intro {p.intro_status}</span>}
              {lists.length > 0 ? (
                <select defaultValue="" onChange={(e) => { if (e.target.value) add(e.target.value, p); e.target.value = ''; }} className="bg-black border border-white/20 h-8 px-1" data-testid={`deal-add-to-list-${p.provider_id}`}>
                  <option value="">+ Add to list</option>{lists.map((l) => <option key={l.list_id} value={l.list_id}>{l.name}</option>)}
                </select>
              ) : <span className="text-zinc-600 flex items-center gap-1"><Plus size={11} />Create a list to save</span>}
            </div>
          ))}
          {res && res.results.length === 0 && <p className="p-6 text-sm text-zinc-500" data-testid="deal-search-empty">No capital providers match these filters yet.</p>}
        </div>
      </div>
    </div>
  );
};
