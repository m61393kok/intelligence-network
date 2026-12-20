import { Star } from 'lucide-react';
import { useFavorites } from '../components/nav/favorites';
import React, { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, Loader2, ShieldAlert } from 'lucide-react';
import { LineChart, Line, ResponsiveContainer, Tooltip, YAxis } from 'recharts';
import DashboardLayout from '../components/layout/DashboardLayout';
import { BusinessSection } from '../components/gm/Business';
import { CountryProviders } from '../components/svc/CountryProviders';
import { CountrySponsors } from '../components/svc/CountrySponsors';
import { call, Status, Gap, Source, fmtNum } from '../components/gm/common';

const Section = ({ title, id, children, gaps = [] }) => (
  <section className="border border-white/10 p-5" data-testid={`gm-section-${id}`}>
    <h2 className="text-[11px] uppercase tracking-[0.3em] text-zinc-400 mb-4">{title}</h2>
    {children}
    {gaps.length > 0 && <div className="grid md:grid-cols-2 gap-2 mt-4">{gaps.map((g, i) => <Gap key={i} g={g} i={`${id}-${i}`} />)}</div>}
  </section>
);

const Equities = ({ s }) => (
  <Section title="Equities & exchange indexes" id="equities" gaps={s.gaps}>
    {s.instruments.map((q) => (
      <div key={q.ticker} data-testid={`gm-quote-${q.ticker}`}>
        <div className="flex flex-wrap items-baseline gap-3"><span className="font-mono text-lg font-bold">{q.ticker}</span><span className="text-xs text-zinc-500">{q.exchange}</span><Status s={q.status} testid="gm-quote-status" /></div>
        <div className="grid grid-cols-3 sm:grid-cols-6 gap-3 mt-3 font-mono text-sm">
          {[['Price', q.price], ['Open', q.open], ['High', q.high], ['Low', q.low], ['Prev close', q.close], ['Change', q.change_pct != null ? `${q.change_pct.toFixed(2)}%` : null]].map(([k, v]) => (
            <div key={k}><p className="text-[10px] text-zinc-500 uppercase">{k}</p><p>{v ?? '—'}</p></div>
          ))}
        </div>
        <Source>{q.source} · {q.currency} · as of {q.as_of || '—'} · {q.name}</Source>
      </div>
    ))}
  </Section>
);

const Fx = ({ s }) => (
  <Section title="FX & rates" id="fx" gaps={s.gaps}>
    <div className="space-y-2">
      {s.pairs.map((p) => (
        <div key={p.pair} className="flex flex-wrap items-center gap-3" data-testid={`gm-fx-${p.pair.replace('/', '-')}`}>
          <span className="font-mono font-bold w-24">{p.pair}</span><span className="font-mono">{p.rate}</span><Status s={p.status} /><Source>{p.source} · {p.as_of}</Source>
        </div>
      ))}
    </div>
    {s.history?.points?.length > 1 && (
      <div className="h-32 mt-4" data-testid="gm-fx-history">
        <ResponsiveContainer><LineChart data={s.history.points}><YAxis hide domain={['auto', 'auto']} /><Tooltip contentStyle={{ background: '#000', border: '1px solid #333' }} labelFormatter={(i) => s.history.points[i]?.date} /><Line dataKey="rate" stroke="#fff" dot={false} strokeWidth={1.5} /></LineChart></ResponsiveContainer>
        <Source>{s.history.series} · last 90 days · {s.history.source} · <Status s="Historical" /></Source>
      </div>
    )}
  </Section>
);

const Economics = ({ s }) => (
  <Section title="Economics & trade" id="economics" gaps={s.gaps}>
    <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-3">
      {s.indicators.map((i) => (
        <div key={i.code} className="border border-white/10 p-3" data-testid={`gm-econ-${i.code}`}>
          <div className="flex items-center justify-between gap-2"><p className="text-xs text-zinc-400">{i.indicator}</p><Status s={i.status} /></div>
          <p className="font-mono text-xl mt-1">{fmtNum(i.value, i.unit)}{i.unit !== 'USD' ? <span className="text-xs text-zinc-500 ml-1">{i.unit}</span> : null}</p>
          <Source>{i.source} · reference period {i.period}</Source>
        </div>
      ))}
    </div>
    <p className="text-[10px] uppercase tracking-[0.3em] text-zinc-500 mt-5 mb-2">Commodity benchmarks</p>
    {s.commodities.map((c) => (
      <div key={c.ticker} className="flex flex-wrap items-center gap-3 text-sm py-1"><span>{c.benchmark}</span><span className="font-mono">{c.price ?? '—'} {c.currency}</span><Status s={c.status} /><Source>{c.source} · {c.as_of || '—'}</Source></div>
    ))}
  </Section>
);

const News = ({ s }) => (
  <Section title="News & disclosures" id="news" gaps={s.items.length ? [] : [{ section: 'Headlines', reason: 'No attributed headlines returned', needed: 'Licensed news vendor' }]}>
    {s.items.map((n, i) => (
      <a key={i} href={n.url} target="_blank" rel="noopener noreferrer" className="block py-2 border-b border-white/5 hover:text-white" data-testid={`gm-news-${i}`}>
        <p className="text-sm text-zinc-200">{n.headline}</p>
        <Source>{n.outlet} · {n.published_at ? new Date(n.published_at).toLocaleString() : 'time not given'}</Source>
      </a>
    ))}
    <Source>Via {s.aggregator}</Source>
  </Section>
);

const OrgProfile = ({ id }) => {
  const [o, setO] = useState(null);
  useEffect(() => { call(`/gm/org/${id}`).then(setO).catch(() => setO(false)); }, [id]);
  if (o === null) return <Loader2 className="w-6 h-6 animate-spin" />;
  if (!o) return <p className="text-zinc-500">Profile not found.</p>;
  return (
    <div data-testid="gm-org-profile">
      <span className="text-[10px] uppercase tracking-[0.3em] border border-white/40 px-2 py-0.5" data-testid="gm-org-label">{o.label}</span>
      <h1 className="text-4xl font-bold mt-3">{o.name}</h1>
      <p className="text-zinc-400 mt-2">{o.region} · Internal ID <span className="font-mono">{o.app_id}</span> · No official M49/ISO code · Not a payment jurisdiction</p>
      <div className="border border-white/20 p-4 mt-6 flex gap-3" data-testid="gm-org-verification"><ShieldAlert className="w-5 h-5 shrink-0" /><div><p className="font-semibold">Verification status: {o.verification_status}</p><p className="text-sm text-zinc-400">{o.verification_note}</p><Source>{o.attribution}</Source></div></div>
      <div className="border border-white/10 p-4 mt-4"><p className="text-[11px] uppercase tracking-[0.3em] text-zinc-400 mb-2">Before any payment application</p><ul className="list-disc pl-5 text-sm text-zinc-300 space-y-1">{o.payment_requirements.map((r) => <li key={r}>{r}</li>)}</ul></div>
    </div>
  );
};

export default function CountryProfile() {
  const { slug, orgId } = useParams();
  const [d, setD] = useState(null);
  useEffect(() => { if (!orgId) { setD(null); call(`/gm/countries/${slug}`).then(setD).catch(() => setD(false)); } }, [slug, orgId]);
  return (
    <DashboardLayout>
      <div className="p-6 sm:p-10 max-w-7xl space-y-5" data-testid="gm-profile-page">
        <Link to="/global-markets" className="text-xs uppercase tracking-[0.25em] text-zinc-400 hover:text-white flex items-center gap-2" data-testid="gm-back"><ArrowLeft className="w-4 h-4" />Global Markets</Link>
        {orgId ? <OrgProfile id={orgId} /> : d === null ? <Loader2 className="w-6 h-6 animate-spin" /> : !d ? <p className="text-zinc-500">Country not found.</p> : (
          <>
            <div>
              <p className="text-[10px] uppercase tracking-[0.4em] text-zinc-500">{d.country.region} · {d.country.subregion}</p>
              <div className="flex items-center gap-3 mt-2"><h1 className="text-4xl sm:text-5xl font-bold" data-testid="gm-country-name">{d.country.name}</h1><StarCountry slug={d.country.slug} name={d.country.name} /></div>
              <p className="font-mono text-xs text-zinc-500 mt-2">M49 {d.country.m49} · ISO {d.country.iso2}/{d.country.iso3} · {(d.country.currencies || []).join(', ')} · Roster retrieved {d.country.roster_retrieved_at}</p>
              <div className="flex flex-wrap gap-2 mt-4" data-testid="gm-coverage">{Object.entries(d.coverage).map(([k, s]) => <span key={k} className="flex items-center gap-1 text-[10px] font-mono uppercase text-zinc-500">{k.replace('_', ' ')}<Status s={s} /></span>)}</div>
              <p className="text-xs text-zinc-500 mt-3">{d.payment_note}</p>
            </div>
            <CountrySponsors country={d.country.name} />
            <Equities s={d.sections.equities} />
            <Section title="Company data" id="company" gaps={d.sections.company_data.gaps} />
            <Section title="Government & corporate debt" id="debt" gaps={d.sections.debt.gaps} />
            <Fx s={d.sections.fx} />
            <Economics s={d.sections.economics} />
            <BusinessSection slug={d.country.slug} />
            <CountryProviders country={d.country.name} />
            <News s={d.sections.news} />
          </>
        )}
      </div>
    </DashboardLayout>
  );
}

const StarCountry = ({ slug, name }) => {
  const { favorites, toggle } = useFavorites(true);
  const on = favorites.includes(slug);
  return (
    <button type="button" onClick={() => toggle(slug)} aria-label={on ? `Unstar ${name}` : `Star ${name}`} title={on ? 'Starred — pinned in menu search' : 'Star to pin in menu search'}
      className={`p-2 border transition-colors ${on ? 'border-white text-white' : 'border-white/20 text-zinc-400 hover:text-white'}`} data-testid="gm-star-country">
      <Star size={18} className={on ? 'fill-white' : ''} />
    </button>
  );
};
