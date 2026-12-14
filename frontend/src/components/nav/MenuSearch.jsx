import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Search, Globe2, Building2, Star } from 'lucide-react';
import { useAuth } from '../../App';
import { useFavorites } from './favorites';

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;
let indexCache = null;

const useIndex = () => {
  const [idx, setIdx] = useState(indexCache);
  useEffect(() => {
    if (indexCache) return;
    fetch(`${API}/gm/search-index`).then((r) => r.json()).then((d) => { indexCache = d; setIdx(d); }).catch(() => {});
  }, []);
  return idx;
};

export const MenuSearch = ({ groups, onGo, autoFocus }) => {
  const [q, setQ] = useState('');
  const [sel, setSel] = useState(0);
  const idx = useIndex();
  const { user } = useAuth();
  const { favorites, toggle } = useFavorites(!!user);
  const inputRef = useRef(null);
  useEffect(() => { if (autoFocus) inputRef.current?.focus(); }, [autoFocus]);

  const results = useMemo(() => {
    const s = q.trim().toLowerCase();
    const toCountry = (c) => ({ key: c.slug, slug: c.slug, label: c.name, sub: `${c.region} · ${(c.currencies || []).join(', ')}`, icon: Globe2,
      item: { path: `/global-markets/${c.slug}`, member: true } });
    if (!s) return (idx?.countries || []).filter((c) => favorites.includes(c.slug)).map(toCountry);
    const services = groups.flatMap((g) => g.items.map((it) => ({ ...it, group: g.label })))
      .filter((it) => `${it.label} ${it.desc} ${it.group}`.toLowerCase().includes(s))
      .map((it) => ({ key: it.path, label: it.label, sub: it.group, icon: it.icon, item: it }));
    const countries = (idx?.countries || []).filter((c) => c.name.toLowerCase().includes(s) || [c.iso2, c.iso3].some((x) => x && x.toLowerCase() === s)
      || (c.currencies || []).some((x) => x.toLowerCase() === s))
      .sort((a, b) => favorites.includes(b.slug) - favorites.includes(a.slug))
      .slice(0, 8).map(toCountry);
    const orgs = (idx?.organizations || []).filter((o) => o.name.toLowerCase().includes(s))
      .map((o) => ({ key: o.app_id, label: o.name, sub: o.label || 'Organization profile', icon: Building2,
        item: { path: `/global-markets/org/${o.app_id}`, member: true } }));
    const starred = countries.filter((c) => favorites.includes(c.slug));
    return [...starred, ...services, ...countries.filter((c) => !favorites.includes(c.slug)), ...orgs].slice(0, 12);
  }, [q, idx, groups, favorites]);

  useEffect(() => setSel(0), [q]);
  const onKey = (e) => {
    if (e.key === 'ArrowDown') { e.preventDefault(); setSel((v) => Math.min(v + 1, results.length - 1)); }
    if (e.key === 'ArrowUp') { e.preventDefault(); setSel((v) => Math.max(v - 1, 0)); }
    if (e.key === 'Enter' && results[sel]) { onGo(results[sel].item); setQ(''); }
  };

  return (
    <div className="relative" data-testid="menu-search">
      <div className="flex items-center gap-2 border border-white/15 bg-black px-3 h-10 focus-within:border-white transition-colors">
        <Search size={14} className="text-zinc-500" />
        <input ref={inputRef} value={q} onChange={(e) => setQ(e.target.value)} onKeyDown={onKey}
          placeholder="Search services or countries…  ( / )" className="bg-transparent flex-1 text-sm text-white outline-none placeholder:text-zinc-600"
          data-testid="menu-search-input" />
      </div>
      {!q.trim() && user && (
        <p className="mt-2 px-1 font-mono text-[10px] uppercase tracking-[0.3em] text-zinc-500" data-testid="menu-search-starred-label">
          {results.length ? 'Starred countries' : 'Star countries to pin them here'}
        </p>
      )}
      {(q.trim() || results.length > 0) && (
        <div className="mt-1 border border-white/15 bg-black max-h-80 overflow-y-auto" data-testid="menu-search-results">
          {results.length === 0 && <p className="px-3 py-3 text-xs text-zinc-500" data-testid="menu-search-empty">No matches for “{q}”</p>}
          {results.map((r, i) => {
            const Icon = r.icon;
            const starred = r.slug && favorites.includes(r.slug);
            return (
              <div key={`${r.key}-${i}`} onMouseEnter={() => setSel(i)} className={`flex items-center transition-colors ${i === sel ? 'bg-white/10' : ''}`}>
                <button type="button" onClick={() => { onGo(r.item); setQ(''); }} className="flex-1 min-w-0 flex items-center gap-3 px-3 py-2 text-left"
                  data-testid={`menu-search-result-${r.key}`}>
                  <Icon size={14} className="text-zinc-400 shrink-0" />
                  <span className="min-w-0"><span className="block text-sm text-white truncate">{r.label}</span>
                    <span className="block text-[11px] text-zinc-500 truncate">{r.sub}</span></span>
                </button>
                {r.slug && user && (
                  <button type="button" onClick={() => toggle(r.slug)} aria-label={starred ? `Unstar ${r.label}` : `Star ${r.label}`}
                    className="px-3 py-2 text-zinc-500 hover:text-white transition-colors" data-testid={`menu-search-star-${r.slug}`}>
                    <Star size={14} className={starred ? 'fill-white text-white' : ''} />
                  </button>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};
