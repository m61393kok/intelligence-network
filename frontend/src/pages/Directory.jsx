import React, { useCallback, useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { toast } from 'sonner';
import { Search } from 'lucide-react';
import { useAuth } from '../App';
import { call } from '../components/gm/common';
import { Shell, inp } from '../components/svc/Shell';
import { Banner, Card, AdvertiseForm, MyListings, DirectoryAdmin, track } from '../components/svc/DirectoryParts';

export default function Directory() {
  const { user, login } = useAuth();
  const [d, setD] = useState(null);
  const [cat, setCat] = useState('');
  const [q, setQ] = useState('');
  const [plan, setPlan] = useState('featured');
  const [params, setParams] = useSearchParams();
  const load = useCallback(() => call(`/directory?${new URLSearchParams({ ...(cat && { category: cat }), ...(q && { q }) })}`).then(setD).catch(() => {}), [cat, q]);
  useEffect(() => { const t = setTimeout(load, 250); return () => clearTimeout(t); }, [load]);
  useEffect(() => { if (d) track('view', d.items.map((l) => l.listing_id)); }, [d]);
  const loaded = !!d;
  useEffect(() => { if (loaded && window.location.hash) setTimeout(() => document.getElementById(window.location.hash.slice(1))?.scrollIntoView({ behavior: 'smooth' }), 50); }, [loaded]);
  useEffect(() => {
    const sid = params.get('listing_session');
    if (!sid) return;
    call(`/directory/status/${sid}`).then((r) => {
      toast.success(r.status === 'paid' ? (r.purpose === 'upgrade' ? 'Upgraded to Featured — 30 more days added' : r.purpose === 'renew' ? 'Renewed — 30 more days added' : 'Payment received — your ad goes live once we approve it') : 'Payment processing', { id: sid });
      setParams({}, { replace: true });
    }).catch(() => {});
  }, [params, setParams]);
  return (
    <Shell testid="directory-page">
      <p className="text-[10px] uppercase tracking-[0.4em] text-zinc-500">Services · Professional services</p>
      <h1 className="text-4xl sm:text-5xl lg:text-6xl font-bold tracking-tight mt-4 max-w-4xl">Professional Services Directory</h1>
      <p className="text-zinc-400 mt-6 max-w-2xl">Lawyers, accountants, advisers, bankers, logistics firms and real-estate brokers serving the Wall Street Terminal audience.</p>
      <a href="#advertise" className="inline-block mt-6 border border-white px-6 h-11 leading-[2.75rem] text-[11px] uppercase tracking-[0.3em]" data-testid="directory-advertise-cta">Advertise here</a>
      {!!d?.banners.length && <div className="grid md:grid-cols-2 gap-4 mt-12" data-testid="directory-banners">{d.banners.map((b) => <Banner key={b.listing_id} b={b} />)}</div>}
      <div className="mt-12 flex flex-wrap gap-2 items-center">
        <div className="relative w-full sm:w-72"><Search size={14} className="absolute left-3 top-3.5 text-zinc-500" /><input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search providers, cities…" className={`${inp} pl-9`} data-testid="directory-search" /></div>
        {['', ...(d?.categories || [])].map((c) => (
          <button key={c || 'all'} type="button" onClick={() => setCat(c)} data-testid={`directory-filter-${c ? c.split(' ')[0].toLowerCase().replace(/,/g, '') : 'all'}`}
            className={`px-3 h-9 text-xs border ${cat === c ? 'bg-white text-black' : 'border-white/20 text-zinc-300'}`}>{c || 'All'}</button>
        ))}
      </div>
      <div className="grid md:grid-cols-2 gap-4 mt-6" data-testid="directory-list">
        {(d?.items || []).map((l) => <Card key={l.listing_id} l={l} />)}
        {d && !d.items.length && <p className="text-zinc-500 text-sm" data-testid="directory-empty">No providers listed here yet — be the first to advertise.</p>}
      </div>
      {user && <MyListings />}
      <section id="advertise" className="mt-20 max-w-5xl scroll-mt-24" data-testid="directory-advertise">
        <h2 className="text-[11px] uppercase tracking-[0.35em] text-zinc-400">Advertise your services</h2>
        {d && <AdvertiseForm plans={d.plans} categories={d.categories} plan={plan} setPlan={setPlan} user={user} login={login} other={d.other_country} max={d.max_serves} />}
      </section>
      {user?.is_admin && <DirectoryAdmin reload={load} />}
    </Shell>
  );
}
