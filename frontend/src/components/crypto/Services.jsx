import React, { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { toast } from 'sonner';
import { Loader2 } from 'lucide-react';
import { call } from '../gm/common';

const inp = 'bg-black border border-white/20 h-10 px-2 text-sm';

export const KushKanda = () => {
  const [d, setD] = useState(null);
  useEffect(() => { call('/crypto/kushkanda').then(setD).catch(() => {}); }, []);
  const join = () => call('/crypto/kushkanda/waitlist', 'POST').then((r) => { setD({ ...d, waitlist: r.waitlist, joined: true }); toast.success("You're on the KushKanda waitlist"); }).catch((e) => toast.error(e.message));
  return (
    <section className="border border-white p-6" data-testid="kushkanda-card">
      <p className="text-[10px] uppercase tracking-[0.4em] text-zinc-500">{d?.status === 'launched' ? 'Live' : 'Coming soon'}</p>
      <h2 className="text-3xl font-bold mt-2">KushKanda</h2>
      <p className="text-sm text-zinc-400 mt-2 max-w-xl">{d?.status === 'launched' ? 'KushKanda is live. Buy and sell through the official link.' : 'KushKanda buying and selling will open here at launch. It is not live yet — there is no price, sale or trading today.'}</p>
      <div className="mt-4 flex items-center gap-4">
        <button type="button" disabled={d?.joined} onClick={join} className="bg-white text-black px-5 h-10 text-[11px] uppercase tracking-[0.2em] font-semibold disabled:opacity-40" data-testid="kushkanda-join">{d?.joined ? 'On the waitlist' : 'Join the waitlist'}</button>
        <span className="font-mono text-xs text-zinc-500" data-testid="kushkanda-count">{d ? `${d.waitlist} waiting` : ''}</span>
        {d?.status === 'launched'
          ? <a href={d.buy_url} target="_blank" rel="noopener noreferrer" className="border border-white px-4 h-10 inline-flex items-center text-[11px] uppercase tracking-[0.2em] hover:bg-white hover:text-black" data-testid="kushkanda-buy">Buy · Sell KushKanda</a>
          : <button type="button" disabled className="border border-white/20 px-4 h-10 text-[11px] uppercase tracking-[0.2em] text-zinc-600" data-testid="kushkanda-buy-disabled">Buy · Sell (at launch)</button>}
      </div>
    </section>
  );
};

export const Promote = () => {
  const [params, setParams] = useSearchParams();
  const [feat, setFeat] = useState(null);
  const [f, setF] = useState({ plan: 'week', name: '', ticker: '', website: '', pitch: '' });
  const [busy, setBusy] = useState(false);
  const loadFeat = () => call('/crypto/featured').then(setFeat).catch(() => {});
  useEffect(() => { loadFeat(); }, []);
  useEffect(() => {
    const sid = params.get('promo_session');
    if (!sid) return undefined;
    let n = 0; let t;
    const poll = async () => {
      const d = await call(`/crypto/promote/status/${sid}`).catch(() => ({}));
      if (d.status === 'paid') { toast.success('Your project is now featured'); setParams({}, { replace: true }); loadFeat(); return; }
      if (++n < 15) t = setTimeout(poll, 2000); else toast('Payment still processing — refresh shortly');
    };
    poll();
    return () => clearTimeout(t);
  }, [params, setParams]);
  const pay = async () => {
    setBusy(true);
    try { const d = await call('/crypto/promote/checkout', 'POST', { ...f, origin_url: window.location.origin }); window.location.href = d.checkout_url; } catch (e) { toast.error(e.message); setBusy(false); }
  };
  return (
    <div className="space-y-8" data-testid="crypto-promote">
      <section>
        <p className="text-[10px] uppercase tracking-[0.3em] text-zinc-500 mb-3">Featured crypto projects · {feat?.label}</p>
        <div className="grid md:grid-cols-3 gap-3">
          {(feat?.items || []).map((p) => (
            <a key={p.promo_id} href={p.website} target="_blank" rel="noopener noreferrer sponsored" className="border border-white/15 p-4 hover:border-white" data-testid={`crypto-featured-${p.promo_id}`}>
              <span className="inline-block text-[9px] uppercase tracking-[0.3em] border border-white/40 px-1.5 py-0.5 mb-2" data-testid={`crypto-sponsored-${p.promo_id}`}>Sponsored</span>
              <p className="font-semibold">{p.name} {p.ticker && <span className="font-mono text-xs text-zinc-500">{p.ticker}</span>}</p>
              <p className="text-xs text-zinc-400 mt-1">{p.pitch}</p>
            </a>
          ))}
          {feat && !feat.items.length && <p className="text-sm text-zinc-500" data-testid="crypto-featured-empty">No featured projects yet — be the first.</p>}
        </div>
      </section>
      <section className="border border-white/15 p-6 space-y-3 max-w-3xl">
        <h3 className="text-xl font-bold">Promote your crypto project</h3>
        <div className="grid sm:grid-cols-2 gap-2">
          {[['week', '7 days · $499.99'], ['month', '30 days · $999.99']].map(([k, l]) => <button key={k} type="button" onClick={() => setF({ ...f, plan: k })} data-testid={`crypto-promo-plan-${k}`} className={`h-11 border text-sm ${f.plan === k ? 'bg-white text-black' : 'border-white/25'}`}>{l}</button>)}
          <input value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} placeholder="Project name" className={inp} data-testid="crypto-promo-name" />
          <input value={f.ticker} onChange={(e) => setF({ ...f, ticker: e.target.value })} placeholder="Ticker (optional)" className={inp} data-testid="crypto-promo-ticker" />
          <input value={f.website} onChange={(e) => setF({ ...f, website: e.target.value })} placeholder="https://" className={`${inp} sm:col-span-2`} data-testid="crypto-promo-website" />
          <textarea value={f.pitch} onChange={(e) => setF({ ...f, pitch: e.target.value })} rows={3} placeholder="One-paragraph pitch (20-400 characters)" className="bg-black border border-white/20 p-2 text-sm sm:col-span-2" data-testid="crypto-promo-pitch" />
        </div>
        <button type="button" disabled={busy} onClick={pay} className="bg-white text-black px-6 h-11 text-[11px] uppercase tracking-[0.25em] font-semibold flex items-center gap-2" data-testid="crypto-promo-pay">{busy && <Loader2 className="w-4 h-4 animate-spin" />}Pay & feature</button>
        <p className="text-[11px] text-zinc-500">Featured listings are labelled Sponsored. Wall Street Terminal does not endorse any token.</p>
      </section>
    </div>
  );
};

export const PressRoom = ({ isAdmin }) => {
  const [pub, setPub] = useState([]);
  const [mine, setMine] = useState([]);
  const [pending, setPending] = useState([]);
  const [f, setF] = useState({ project: '', website: '', announcement: '', contact_email: '' });
  const [busy, setBusy] = useState(false);
  const load = () => {
    call('/crypto/press').then((d) => setPub(d.releases)).catch(() => {});
    call('/crypto/press/mine').then((d) => setMine(d.releases)).catch(() => {});
    if (isAdmin) call('/crypto/press/admin').then((d) => setPending(d.releases)).catch(() => {});
  };
  useEffect(load, [isAdmin]);
  const submit = async () => {
    setBusy(true);
    try { await call('/crypto/press', 'POST', f); toast.success('Draft written — it will be published once approved'); setF({ project: '', website: '', announcement: '', contact_email: '' }); load(); } catch (e) { toast.error(e.message); } finally { setBusy(false); }
  };
  const decide = (r, decision) => call(`/crypto/press/admin/${r.release_id}`, 'POST', { decision }).then(load).catch((e) => toast.error(e.message));
  return (
    <div className="space-y-8" data-testid="crypto-press">
      {isAdmin && pending.length > 0 && (
        <section className="border border-white/30 p-4 space-y-4" data-testid="press-admin-queue">
          <p className="text-[10px] uppercase tracking-[0.3em] text-zinc-500">Awaiting your approval</p>
          {pending.map((r) => (
            <div key={r.release_id} className="text-sm" data-testid={`press-pending-${r.release_id}`}>
              <p className="font-semibold">{r.headline}</p><p className="text-zinc-400 whitespace-pre-wrap text-xs mt-1 max-h-40 overflow-y-auto">{r.body}</p>
              <div className="flex gap-3 mt-2 text-xs"><button type="button" onClick={() => decide(r, 'published')} className="underline" data-testid={`press-publish-${r.release_id}`}>Publish</button><button type="button" onClick={() => decide(r, 'rejected')} className="underline text-zinc-500" data-testid={`press-reject-${r.release_id}`}>Reject</button></div>
            </div>
          ))}
        </section>
      )}
      <section className="border border-white/15 p-6 space-y-2 max-w-3xl">
        <h3 className="text-xl font-bold">Get a press release written</h3>
        <p className="text-xs text-zinc-500">Members describe the news; our AI newsroom drafts a factual release; Wall Street Terminal approves it before it's published.</p>
        <div className="grid sm:grid-cols-2 gap-2">
          <input value={f.project} onChange={(e) => setF({ ...f, project: e.target.value })} placeholder="Project" className={inp} data-testid="press-project" />
          <input value={f.website} onChange={(e) => setF({ ...f, website: e.target.value })} placeholder="https://" className={inp} data-testid="press-website" />
          <input value={f.contact_email} onChange={(e) => setF({ ...f, contact_email: e.target.value })} placeholder="Media contact email" className={`${inp} sm:col-span-2`} data-testid="press-contact" />
          <textarea value={f.announcement} onChange={(e) => setF({ ...f, announcement: e.target.value })} rows={5} placeholder="What are you announcing? Facts only (40+ characters)" className="bg-black border border-white/20 p-2 text-sm sm:col-span-2" data-testid="press-announcement" />
        </div>
        <button type="button" disabled={busy} onClick={submit} className="bg-white text-black px-6 h-11 text-[11px] uppercase tracking-[0.25em] font-semibold flex items-center gap-2" data-testid="press-submit">{busy && <Loader2 className="w-4 h-4 animate-spin" />}{busy ? 'Writing…' : 'Draft my release'}</button>
        {mine.length > 0 && <div className="pt-3 text-xs space-y-1" data-testid="press-mine">{mine.map((r) => <p key={r.release_id}>{r.headline} · <span className="text-zinc-500">{r.status.replace('_', ' ')}</span></p>)}</div>}
      </section>
      <section data-testid="press-published">
        <p className="text-[10px] uppercase tracking-[0.3em] text-zinc-500 mb-3">Press releases</p>
        {pub.map((r) => (
          <article key={r.release_id} className="border-b border-white/10 py-4" data-testid={`press-release-${r.release_id}`}>
            <h4 className="font-semibold">{r.headline}</h4><p className="text-sm text-zinc-400">{r.subheadline}</p>
            <details className="mt-2 text-sm text-zinc-300"><summary className="cursor-pointer text-xs underline">Read release</summary><p className="whitespace-pre-wrap mt-2">{r.body}</p></details>
            <p className="text-[10px] text-zinc-600 mt-1">Press release · {new Date(r.published_at).toLocaleDateString()} · issued by {r.project}</p>
          </article>
        ))}
        {!pub.length && <p className="text-sm text-zinc-500">No releases published yet.</p>}
      </section>
    </div>
  );
};

export const KushKandaAdmin = () => {
  const [url, setUrl] = useState('');
  const [when, setWhen] = useState('');
  const saveDate = () => call('/crypto/kushkanda/admin/launch-date', 'PUT', { launch_at: when ? new Date(when).toISOString() : null }).then(() => toast.success(when ? 'Countdown set on the homepage' : 'Countdown cleared')).catch((e) => toast.error(e.message));
  const launch = () => window.confirm('Launch KushKanda and email everyone on the waitlist now?') && call('/crypto/kushkanda/admin/launch', 'POST', { buy_url: url })
    .then((d) => toast.success(`Launched — emailing ${d.waitlist} people`)).catch((e) => toast.error(e.message));
  return (
    <div className="border border-white/20 p-4 mt-4 flex flex-wrap gap-2 items-center text-xs" data-testid="kushkanda-admin">
      <span className="text-zinc-400">Admin · countdown</span>
      <input type="datetime-local" value={when} onChange={(e) => setWhen(e.target.value)} className={inp} data-testid="kushkanda-admin-date" />
      <button type="button" onClick={saveDate} className="border border-white px-4 h-10 uppercase tracking-[0.2em]" data-testid="kushkanda-admin-date-save">Save date</button>
      <span className="text-zinc-400 ml-4">Launch</span>
      <input value={url} onChange={(e) => setUrl(e.target.value)} placeholder="Official buy link (https://)" className={`${inp} flex-1 min-w-[16rem]`} data-testid="kushkanda-admin-url" />
      <button type="button" disabled={!url.startsWith('https://')} onClick={launch} className="bg-white text-black px-4 h-10 uppercase tracking-[0.2em] font-semibold disabled:opacity-30" data-testid="kushkanda-admin-launch">Launch & email waitlist</button>
    </div>
  );
};
