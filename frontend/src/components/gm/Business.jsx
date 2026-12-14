import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Loader2, Sparkles, ExternalLink } from 'lucide-react';
import { toast } from 'sonner';
import { call, Status, Gap, Source, fmtNum } from './common';

const Cite = ({ url }) => (url ? <a href={url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-0.5 text-[10px] text-zinc-500 underline ml-1">source<ExternalLink size={9} /></a> : null);

const List = ({ title, items, k1, k2, testid }) => (items?.length ? (
  <div data-testid={testid}>
    <p className="text-[10px] uppercase tracking-[0.3em] text-zinc-500 mb-2">{title}</p>
    <ul className="space-y-2 text-sm">{items.map((x, i) => <li key={i}><span className="text-white">{x[k1]}</span> — <span className="text-zinc-400">{x[k2]}</span>{x.evidence ? <span className="text-zinc-500"> ({x.evidence})</span> : null}<Cite url={x.source} /></li>)}</ul>
  </div>
) : null);

export const GuideBody = ({ doc, testid }) => {
  const g = doc.guide;
  return (
    <div className="space-y-6" data-testid={testid}>
      <p className="text-sm text-zinc-300">{g.overview}</p>
      <div className="grid lg:grid-cols-2 gap-6">
        <List title="Trending profitable sectors now" items={g.trending_now} k1="sector" k2="why" testid={`${testid}-trending`} />
        <List title="Setting up a business" items={g.setup_steps} k1="step" k2="detail" testid={`${testid}-setup`} />
        <List title="Taxes" items={g.taxes} k1="item" k2="detail" testid={`${testid}-taxes`} />
        <List title="Incentives" items={g.incentives} k1="item" k2="detail" testid={`${testid}-incentives`} />
        <List title="Risks" items={g.risks} k1="item" k2="detail" testid={`${testid}-risks`} />
      </div>
      {g.outlook?.length > 0 && (
        <div data-testid={`${testid}-outlook`}>
          <p className="text-[10px] uppercase tracking-[0.3em] text-zinc-500 mb-2">Long-range outlook to 2075 · scenarios, not forecasts</p>
          <div className="grid md:grid-cols-3 gap-3">
            {g.outlook.map((h) => (
              <div key={h.horizon} className="border border-white/10 p-3">
                <p className="font-mono text-xs text-white">{h.horizon}</p>
                <ul className="mt-2 space-y-2 text-xs">{h.themes.map((t, i) => <li key={i}><span className="text-white">{t.sector}</span><span className="text-zinc-400"> — {t.rationale}</span><Cite url={t.source} /></li>)}</ul>
              </div>
            ))}
          </div>
        </div>
      )}
      {g.official_links?.length > 0 && (
        <div className="flex flex-wrap gap-3 text-xs">{g.official_links.map((l) => <a key={l.url} href={l.url} target="_blank" rel="noopener noreferrer" className="underline">{l.name}</a>)}</div>
      )}
      <Source>{doc.method} · generated {new Date(doc.generated_at).toLocaleDateString()} · refreshes every 30 days. Not investment or legal advice.</Source>
    </div>
  );
};

export const useGuide = (getPath, postPath) => {
  const [doc, setDoc] = useState(null);
  const timer = useRef(null);
  const poll = useCallback(() => {
    clearTimeout(timer.current);
    getPath().then((d) => { setDoc(d); if (d?.status === 'generating') timer.current = setTimeout(poll, 6000); }).catch(() => {});
  }, [getPath]);
  useEffect(() => () => clearTimeout(timer.current), []);
  const start = async () => {
    try { setDoc(await call(postPath, 'POST')); timer.current = setTimeout(poll, 6000); } catch (e) { toast.error(e.message); }
  };
  return { doc, setDoc, poll, start };
};

export const GuideAction = ({ doc, start, testid }) => {
  const s = doc?.status;
  if (s === 'generating') return <p className="text-sm text-zinc-400 flex items-center gap-2" data-testid={`${testid}-generating`}><Loader2 className="w-4 h-4 animate-spin" />Researching official and news sources… this takes 1–3 minutes</p>;
  return (
    <div className="flex items-center gap-3">
      <button type="button" onClick={start} data-testid={`${testid}-generate`} className="border border-white px-4 h-10 text-[11px] uppercase tracking-[0.2em] hover:bg-white hover:text-black transition-colors flex items-center gap-2">
        <Sparkles size={12} />{s === 'ready' ? 'Refresh research' : 'Research with AI'}
      </button>
      {s === 'failed' && <span className="text-xs text-zinc-500">{doc.error}</span>}
    </div>
  );
};

export const BusinessSection = ({ slug }) => {
  const [d, setD] = useState(null);
  const getPath = useCallback(() => call(`/gm/countries/${slug}/business`).then((x) => { setD(x); return x.guide; }), [slug]);
  const { doc, poll, start } = useGuide(getPath, `/gm/countries/${slug}/business/guide`);
  useEffect(() => { poll(); }, [poll]);
  if (!d) return <section className="border border-white/10 p-5"><Loader2 className="w-4 h-4 animate-spin" /></section>;
  return (
    <section className="border border-white/10 p-5 space-y-6" data-testid="gm-section-business">
      <h2 className="text-[11px] uppercase tracking-[0.3em] text-zinc-400">Doing business</h2>
      <div className="grid md:grid-cols-2 lg:grid-cols-5 gap-3">
        {d.indicators.indicators.map((i) => (
          <div key={i.code} className="border border-white/10 p-3" data-testid={`gm-biz-${i.code}`}>
            <div className="flex items-center justify-between gap-2"><p className="text-[11px] text-zinc-400">{i.indicator}</p><Status s={i.status} /></div>
            <p className="font-mono text-lg mt-1">{fmtNum(i.value, i.unit)}<span className="text-[10px] text-zinc-500 ml-1">{i.unit}</span></p>
            <Source>World Bank WDI · {i.period}</Source>
          </div>
        ))}
      </div>
      <p className="text-[11px] text-zinc-500">{d.indicator_note}</p>
      {[...d.indicators.gaps, ...d.gaps].length > 0 && <div className="grid md:grid-cols-2 gap-2">{[...d.indicators.gaps, ...d.gaps].map((g, i) => <Gap key={i} g={g} i={`biz-${i}`} />)}</div>}
      <div className="border-t border-white/10 pt-5 space-y-4">
        <p className="text-[10px] uppercase tracking-[0.3em] text-zinc-500">Country business guide & trending sectors</p>
        {doc?.status === 'ready' && <GuideBody doc={doc} testid="gm-guide" />}
        <GuideAction doc={doc} start={start} testid="gm-guide" />
      </div>
      <div className="border-t border-white/10 pt-5">
        <p className="text-[10px] uppercase tracking-[0.3em] text-zinc-500 mb-2">Business & investment news · {d.news.aggregator}</p>
        {d.news.items.slice(0, 8).map((n, i) => (
          <a key={i} href={n.url} target="_blank" rel="noopener noreferrer" className="block py-2 border-b border-white/5 text-sm hover:text-white" data-testid={`gm-biz-news-${i}`}>
            {n.headline} <span className="text-zinc-500 text-xs">· {n.outlet}{n.published_at ? ` · ${new Date(n.published_at).toLocaleDateString()}` : ''}</span>
          </a>
        ))}
        {!d.news.items.length && <p className="text-xs text-zinc-500">No business headlines returned right now.</p>}
      </div>
    </section>
  );
};

export const GlobalOutlook = () => {
  const getPath = useCallback(() => call('/gm/global-outlook'), []);
  const { doc, poll, start } = useGuide(getPath, '/gm/global-outlook');
  useEffect(() => { poll(); }, [poll]);
  return (
    <section className="border border-white/15 p-6 mt-8 space-y-4" data-testid="gm-global-outlook">
      <h2 className="text-[11px] uppercase tracking-[0.3em] text-zinc-400">Global business outlook · trending profitable sectors to 2075</h2>
      {doc?.status === 'ready' && <GuideBody doc={doc} testid="gm-global" />}
      {doc && <GuideAction doc={doc} start={start} testid="gm-global" />}
    </section>
  );
};
