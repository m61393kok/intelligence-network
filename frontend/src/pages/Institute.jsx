import React, { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { toast } from 'sonner';
import { ArrowRight } from 'lucide-react';
import { call } from '../components/gm/common';
import { useAuth } from '../App';
import { Shell } from '../components/svc/Shell';
import { Leaderboard } from '../components/wsti/Leaderboard';

const usd = (n) => (n ? `$${n.toLocaleString(undefined, { minimumFractionDigits: 2 })}` : 'Coming soon');

const CourseCard = ({ c, waiting }) => (
  <Link to={`/institute/course/${c.course_id}`} className="group border border-white/15 p-5 flex flex-col gap-3 hover:border-white transition-colors" data-testid={`wsti-course-${c.course_id}`}>
    <div className="flex justify-between gap-3 items-start">
      <span className="font-mono text-[11px] uppercase tracking-[0.2em] text-zinc-400">{c.code}</span>
      <span className="font-mono text-xs" data-testid={`wsti-price-${c.course_id}`}>{c.published ? usd(c.price_usd) : 'Coming soon'}</span>
    </div>
    <p className="text-lg font-semibold leading-snug">{c.title}</p>
    {waiting != null && <span className="self-start text-[10px] uppercase tracking-[0.2em] border border-white/30 px-2 py-0.5" data-testid={`wsti-waitlist-${c.course_id}`}>{waiting} on waitlist</span>}
    <p className="text-sm text-zinc-400 flex-1">{c.summary}</p>
    <p className="text-[11px] text-zinc-500">{c.workload} · Phase {c.launch_phase}{c.published_lessons ? ` · ${c.published_lessons} lessons live` : ' · in development'}</p>
    <span className="text-[11px] uppercase tracking-[0.25em] flex items-center gap-2 group-hover:gap-3 transition-all">View course <ArrowRight className="w-3 h-3" /></span>
  </Link>
);

export default function Institute() {
  const { user } = useAuth();
  const buildPhase = (n) => call(`/institute/admin/build-phase/${n}`, 'POST').then((r) => toast.success(r.started.length ? `AI builder started for ${r.started.join(', ')} — drafts appear on each course page` : 'Those courses are already building')).catch((e) => toast.error(e.message));
  const [d, setD] = useState(null);
  const [route, setRoute] = useState('');
  const [view, setView] = useState('cards');
  useEffect(() => { call('/institute/catalog').then(setD).catch((e) => toast.error(e.message)); }, []);
  const [wait, setWait] = useState(null);
  useEffect(() => { if (user?.is_admin) call('/institute/admin/waitlist').then((r) => setWait(r.counts)).catch(() => {}); }, [user]);
  const shown = useMemo(() => (d?.courses || []).filter((c) => !route || c.routes.includes(route)), [d, route]);
  return (
    <Shell testid="wsti-page">
      <p className="text-[10px] uppercase tracking-[0.4em] text-zinc-500">Wall Street Terminal Institute (WSTI) · Powered by WallStreetTerminal.tv</p>
      <h1 className="text-4xl sm:text-5xl lg:text-6xl font-bold tracking-tight mt-5 max-w-4xl" data-testid="wsti-headline">Your Future Begins on Wall Street.</h1>
      <p className="text-base md:text-lg text-zinc-300 mt-5">Your Journey to Financial Excellence</p>
      <p className="font-mono text-[11px] uppercase tracking-[0.3em] text-zinc-500 mt-3">Exam preparation · Professional training · Career development</p>
      {d && <p className="text-zinc-400 mt-8 max-w-3xl leading-relaxed" data-testid="wsti-intro">{d.intro}</p>}
      {d && (
        <>
          <div className="flex flex-wrap items-center gap-2 mt-14" data-testid="wsti-routes">
            <span className="text-[10px] uppercase tracking-[0.3em] text-zinc-500 mr-2">Career route</span>
            {[['', 'All']].concat(Object.entries(d.routes)).map(([k, v]) => (
              <button key={k || 'all'} type="button" onClick={() => setRoute(k)} className={`h-9 px-4 text-xs border transition-colors ${route === k ? 'bg-white text-black border-white' : 'border-white/20 text-zinc-300 hover:border-white'}`} data-testid={`wsti-route-${k || 'all'}`}>{v}</button>
            ))}
            <button type="button" onClick={() => setView(view === 'cards' ? 'table' : 'cards')} className="ml-auto h-9 px-4 text-xs underline" data-testid="wsti-view-toggle">{view === 'cards' ? 'Course map table' : 'Card view'}</button>
          </div>
          {view === 'cards' && d.groups.map((g) => shown.some((c) => c.group === g) && (
            <section key={g} className="mt-12">
              <h2 className="text-[11px] uppercase tracking-[0.3em] text-zinc-400 border-b border-white/15 pb-3 mb-6">{g}</h2>
              <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">{shown.filter((c) => c.group === g).map((c) => <CourseCard key={c.course_id} c={c} waiting={wait ? (wait[c.course_id] || 0) : null} />)}</div>
            </section>
          ))}
          {view === 'table' && (
            <div className="overflow-x-auto mt-10" data-testid="wsti-map-table">
              <table className="w-full text-xs border-collapse min-w-[64rem]">
                <thead><tr className="text-left text-zinc-500 uppercase tracking-[0.15em]">{['ID', 'Course', 'Target learner', 'Job role', 'Preparation', 'Official requirements', 'Workload', 'Outcomes', 'Final assessment', 'Price'].map((h) => <th key={h} className="p-2 border-b border-white/20 font-normal">{h}</th>)}</tr></thead>
                <tbody>{shown.map((c) => (
                  <tr key={c.course_id} className="align-top border-b border-white/10">
                    <td className="p-2 font-mono">{c.course_id}</td><td className="p-2 text-white">{c.title}</td><td className="p-2">{c.target_learner}</td><td className="p-2">{c.job_role}</td>
                    <td className="p-2">{c.recommended_prep}</td><td className="p-2 text-zinc-400">{c.official_requirements}</td><td className="p-2">{c.workload}</td>
                    <td className="p-2">{c.outcomes.join('; ')}</td><td className="p-2">{c.final_assessment}</td><td className="p-2 font-mono">{usd(c.price_usd)}</td>
                  </tr>
                ))}</tbody>
              </table>
            </div>
          )}
          <section className="mt-20 grid lg:grid-cols-3 gap-6" data-testid="wsti-launch-plan">
            {d.launch_plan.map((p) => (
              <div key={p.phase} className="border-t border-white/30 pt-5">
                <p className="text-sm font-semibold">{p.label}</p>
                <p className="text-sm text-zinc-400 mt-2">{p.why}</p>
                <p className="text-xs text-zinc-500 mt-3">{d.courses.filter((c) => c.launch_phase === p.phase).map((c) => c.code).join(' · ')}</p>
                {user?.is_admin && p.phase === 1 && <Link to="/institute/review" className="ml-3 text-[10px] uppercase tracking-[0.2em] underline underline-offset-4" data-testid="wsti-review-link">Review queue</Link>}
                {user?.is_admin && <button type="button" onClick={() => buildPhase(p.phase)} className="mt-4 h-9 px-4 border border-white/30 text-[11px] uppercase tracking-[0.2em] hover:bg-white hover:text-black transition-colors" data-testid={`wsti-build-phase-${p.phase}`}>Build Phase {p.phase} courses</button>}
              </div>
            ))}
          </section>
          <Leaderboard />
          <section className="mt-14 text-xs text-zinc-500 space-y-2 max-w-3xl" data-testid="wsti-disclaimer">
            {d.proposed_additions.map((p) => <p key={p}>Proposed addition: {p}</p>)}
            <p>WSTI is an independent education provider and is not affiliated with or endorsed by FINRA, MSRB, NASAA, NFA, CFA Institute or CFP Board. Courses do not confer a license, designation or job, and WSTI practice scores do not predict official exam results. Exam facts are checked against official sources; items marked “Needs verification” are still being confirmed.</p>
          </section>
        </>
      )}
    </Shell>
  );
}
