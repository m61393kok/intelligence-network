import React, { useCallback, useEffect, useState } from 'react';
import { Link, useParams, useSearchParams } from 'react-router-dom';
import { toast } from 'sonner';
import { Lock, PlayCircle, Loader2 } from 'lucide-react';
import { useAuth } from '../App';
import { call } from '../components/gm/common';
import { Shell, inp } from '../components/svc/Shell';
import { Professor, Md } from '../components/wsti/Professor';
import { OfferCountdown, CourseProgress } from '../components/wsti/CourseExtras';

const usd = (n) => (n ? `$${n.toLocaleString(undefined, { minimumFractionDigits: 2 })}` : 'Coming soon');
const btn = 'h-9 px-4 border border-white/30 text-[11px] uppercase tracking-[0.2em] hover:bg-white hover:text-black transition-colors disabled:opacity-40';

const AdminPanel = ({ c, reload }) => {
  const [price, setPrice] = useState(c.price_usd ?? '');
  const [mod, setMod] = useState(c.modules?.[0]?.module_id || '');
  const build = (command, module_id) => call(`/institute/admin/courses/${c.course_id}/build`, 'POST', { command, module_id }).then(() => { toast.success('AI builder started — drafts appear below as they finish'); reload(); }).catch((e) => toast.error(e.message));
  const running = c.jobs?.some((j) => j.status === 'running');
  const publish = () => call(`/institute/admin/courses/${c.course_id}/publish`, 'POST').then((r) => { toast.success(r.emails === 'sending' ? 'Course published — launch emails are going out' : 'Course published (launch emails were already sent)'); reload(); }).catch((e) => toast.error(e.message));
  return (
    <div className="border border-white/20 p-5 space-y-4 mt-10" data-testid="wsti-admin">
      <p className="text-[10px] uppercase tracking-[0.3em] text-zinc-400">Admin · AI course builder</p>
      <div className="flex flex-wrap gap-2 items-center">
        <input type="number" step="0.01" min="0" value={price} onChange={(e) => setPrice(e.target.value)} placeholder="Price (USD)" className={`${inp} w-40`} data-testid="wsti-admin-price" />
        <button type="button" className={btn} onClick={() => call(`/institute/admin/courses/${c.course_id}`, 'PUT', { price_usd: price === '' ? null : Number(price) }).then(() => { toast.success('Price saved'); reload(); }).catch((e) => toast.error(e.message))} data-testid="wsti-admin-price-save">Save price</button>
      </div>
      <div className="flex flex-wrap gap-3 items-center">
        <button type="button" className="h-9 px-5 bg-white text-black text-[11px] uppercase tracking-[0.2em] font-semibold" onClick={publish} data-testid="wsti-publish-course">{c.published ? 'Published' : 'Publish course & email members'}</button>
        <span className="font-mono text-sm" data-testid="wsti-waitlist-count">{c.waitlist ?? 0} waiting</span>
        <span className="text-xs text-zinc-500" data-testid="wsti-launch-status">{c.published_at ? `Launched ${new Date(c.published_at).toLocaleDateString()} · emails ${c.launch_email_status || 'sending'}${c.launch_emails_sent != null ? ` (${c.launch_emails_sent} sent)` : ''}` : 'Sends one launch email to every account and everyone who tapped “Notify me” (opt-outs excluded).'}</span>
        <Link to="/institute/review" className="text-[10px] uppercase tracking-[0.2em] underline underline-offset-4" data-testid="wsti-open-review">Review queue</Link>
      </div>
      <div className="flex flex-wrap gap-2 items-center">
        <button type="button" disabled={running} className={btn} onClick={() => build('FULL')} data-testid="wsti-build-full">Build the whole course</button>
        <button type="button" disabled={running} className={btn} onClick={() => build('COURSE')} data-testid="wsti-build-course">Syllabus + first lesson</button>
        {c.modules?.length > 0 && (
          <>
            <select value={mod} onChange={(e) => setMod(e.target.value)} className={`${inp} w-64`} data-testid="wsti-build-module-select">{c.modules.map((m) => <option key={m.module_id} value={m.module_id}>{m.module_id} · {m.title}</option>)}</select>
            <button type="button" disabled={running || !mod} className={btn} onClick={() => build('MODULE', mod)} data-testid="wsti-build-module">Write this module</button>
          </>
        )}
      </div>
      <p className="text-xs text-zinc-500">The builder reads the official source pages on file, writes complete lessons with five original questions each, and saves them as drafts. Nothing is visible to students until you approve it.</p>
      {c.jobs?.map((j) => <p key={j.job_id} className="text-xs text-zinc-400" data-testid={`wsti-job-${j.job_id}`}>{new Date(j.created_at).toLocaleString()} · {j.command} {j.module_id || ''} · {j.status}{j.progress ? ` · ${j.progress}` : ''}{j.error ? ` · ${j.error}` : ''}{j.status === 'running' && <Loader2 className="inline w-3 h-3 ml-2 animate-spin" />}</p>)}
      {c.gaps?.length > 0 && <p className="text-xs text-zinc-400">Gaps flagged by the builder: {c.gaps.join('; ')}</p>}
    </div>
  );
};

const NotifyMe = ({ courseId, user }) => {
  const [done, setDone] = useState(false);
  const [pending, setPending] = useState(false);
  const [email, setEmail] = useState('');
  useEffect(() => { if (user) call(`/institute/courses/${courseId}/notify`).then((r) => setDone(r.notified)).catch(() => {}); }, [courseId, user]);
  if (pending) return <span className="text-sm text-zinc-300" data-testid="wsti-notify-pending">Check your inbox — confirm your email to join the waitlist</span>;
  if (done) return <span className="text-sm text-zinc-300" data-testid="wsti-notify-done">We'll email you when it opens</span>;
  const go = (e) => { e.preventDefault(); call(`/institute/courses/${courseId}/notify`, 'POST', { email: user ? null : email }).then((r) => (r.confirmed ? setDone(true) : setPending(true))).catch((er) => toast.error(er.message)); };
  return (
    <form onSubmit={go} className="flex gap-2" data-testid="wsti-notify-form">
      {!user && <input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@email.com" className={`${inp} w-56`} data-testid="wsti-notify-email" />}
      <button type="submit" className="h-11 px-6 border border-white text-[11px] uppercase tracking-[0.25em] hover:bg-white hover:text-black transition-colors" data-testid="wsti-notify-btn">Notify me</button>
    </form>
  );
};

export default function InstituteCourse() {
  const { courseId } = useParams();
  const [params, setParams] = useSearchParams();
  const { user, login } = useAuth();
  const [c, setC] = useState(null);
  const [busy, setBusy] = useState(false);
  const load = useCallback(() => call(`/institute/courses/${courseId}`).then(setC).catch((e) => toast.error(e.message)), [courseId]);
  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    const sid = params.get('wsti_session');
    if (!sid || !user) return undefined;
    let n = 0;
    const t = setInterval(() => {
      n += 1;
      call(`/institute/status/${sid}`).then((r) => { if (r.status === 'paid' || n > 15) { clearInterval(t); if (r.status === 'paid') { toast.success('You are enrolled — welcome to WSTI'); setParams({}, { replace: true }); load(); } } }).catch(() => clearInterval(t));
    }, 2000);
    return () => clearInterval(t);
  }, [params, user, load, setParams]);
  useEffect(() => { if (!c?.jobs?.some((j) => j.status === 'running')) return undefined; const t = setInterval(load, 8000); return () => clearInterval(t); }, [c, load]);
  if (!c) return <Shell testid="wsti-course-page"><p className="text-zinc-500">Loading…</p></Shell>;
  const buy = () => {
    if (!user) { login(`/institute/course/${courseId}`); return; }
    setBusy(true);
    call(`/institute/courses/${courseId}/checkout`, 'POST').then((r) => { window.location.href = r.checkout_url; }).catch((e) => { toast.error(e.message); setBusy(false); });
  };
  const byModule = (c.modules?.length ? c.modules : [{ module_id: '', title: 'Lessons' }]).map((m) => ({ ...m, lessons: c.lessons.filter((l) => !m.module_id || l.module_id === m.module_id) }));
  return (
    <Shell testid="wsti-course-page">
      <Link to="/institute" className="text-[10px] uppercase tracking-[0.3em] text-zinc-500 hover:text-white" data-testid="wsti-back">← Wall Street Terminal Institute</Link>
      <p className="font-mono text-xs text-zinc-400 mt-8">{c.course_id} · {c.group}</p>
      <h1 className="text-4xl sm:text-5xl font-bold tracking-tight mt-3 max-w-4xl" data-testid="wsti-course-title">{c.title}</h1>
      {c.routes?.includes('trading') && <p className="text-zinc-300 mt-4">From Classroom to Trading Floor.</p>}
      <p className="text-zinc-400 mt-5 max-w-3xl">{c.summary}</p>
      <div className="flex flex-wrap items-center gap-4 mt-8">
        {c.offer ? (
          <span className="flex items-baseline gap-3" data-testid="wsti-offer">
            <span className="font-mono text-2xl" data-testid="wsti-course-price">{usd(c.offer.price_usd)}</span>
            <s className="font-mono text-zinc-500">{usd(c.price_usd)}</s>
            <span className="text-[10px] uppercase tracking-[0.2em] bg-white text-black px-2 py-0.5">Waitlist ${c.offer.off_usd} off until {new Date(c.offer.ends_at).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' })}</span>
          </span>
        ) : <span className="font-mono text-2xl" data-testid="wsti-course-price">{usd(c.price_usd)}</span>}
        {c.enrolled ? <span className="border border-white px-4 h-11 flex items-center text-[11px] uppercase tracking-[0.25em]" data-testid="wsti-enrolled">Enrolled</span>
          : !c.published ? <NotifyMe courseId={c.course_id} user={user} />
          : c.price_usd ? <button type="button" onClick={buy} disabled={busy} className="bg-white text-black h-11 px-8 text-[11px] uppercase tracking-[0.3em] font-semibold disabled:opacity-50" data-testid="wsti-buy">{busy ? 'Opening checkout…' : 'Enroll now'}</button>
            : <span className="text-sm text-zinc-500">Enrollment opens soon</span>}
        <span className="text-xs text-zinc-500">Online course only — official exam fees are paid separately to the exam provider.</span>
      </div>
      {c.offer && <OfferCountdown offer={c.offer} onEnd={load} />}
      {c.enrolled && <CourseProgress courseId={c.course_id} />}
      <div className="grid lg:grid-cols-3 gap-6 mt-14 text-sm">
        <div><p className="text-[10px] uppercase tracking-[0.3em] text-zinc-500 mb-2">Who should enroll</p><p className="text-zinc-300">{c.target_learner} · {c.job_role}</p><p className="text-zinc-500 mt-2">Recommended preparation: {c.recommended_prep}</p></div>
        <div><p className="text-[10px] uppercase tracking-[0.3em] text-zinc-500 mb-2">You will be able to</p><ul className="list-disc ml-4 text-zinc-300 space-y-1">{c.outcomes.map((o) => <li key={o}>{o}</li>)}</ul><p className="text-zinc-500 mt-2">{c.workload}</p></div>
        <div data-testid="wsti-requirements"><p className="text-[10px] uppercase tracking-[0.3em] text-zinc-500 mb-2">Official requirements</p><p className="text-zinc-300">{c.official_requirements}</p>
          {c.sources?.map((s) => <a key={s.url} href={s.url} target="_blank" rel="noreferrer" className="block text-xs underline text-zinc-400 mt-2">{s.title} (checked {s.checked})</a>)}</div>
      </div>
      {c.study_plan && <details className="mt-10 border border-white/15 p-4"><summary className="cursor-pointer text-sm">Study plan (WSTI pacing)</summary><div className="mt-4"><Md>{c.study_plan}</Md></div></details>}
      <section className="mt-14" data-testid="wsti-syllabus">
        <h2 className="text-[11px] uppercase tracking-[0.3em] text-zinc-400 border-b border-white/15 pb-3">Syllabus</h2>
        {!c.lessons.length && <p className="text-zinc-500 mt-6" data-testid="wsti-no-lessons">Lessons for this course are being written and reviewed. Enrolled students get every lesson as it is published.</p>}
        {byModule.map((m) => (
          <div key={m.module_id || 'all'} className="mt-6">
            {m.module_id && <p className="text-sm font-semibold">{m.module_id} · {m.title} <span className="text-zinc-500 font-normal">— {m.official_topic}</span></p>}
            {m.lessons.map((l) => (
              <div key={l.lesson_id} className="flex items-center gap-3 py-3 border-b border-white/10 text-sm" data-testid={`wsti-lesson-row-${l.lesson_id}`}>
                {l.locked ? <Lock className="w-4 h-4 text-zinc-600" /> : <PlayCircle className="w-4 h-4" />}
                {l.locked ? <span className="text-zinc-500 flex-1">{l.title}</span> : <Link to={`/institute/lesson/${l.lesson_id}`} className="flex-1 hover:underline" data-testid={`wsti-lesson-link-${l.lesson_id}`}>{l.title}</Link>}
                {l.lesson_id === c.preview_lesson && !c.enrolled && <span className="text-[10px] uppercase tracking-[0.2em] border border-white/30 px-2">Free preview</span>}
                {c.is_admin && <span className={`text-[10px] uppercase tracking-[0.2em] px-2 ${l.status === 'approved' ? 'bg-white text-black' : 'border border-white/30 text-zinc-400'}`} data-testid={`wsti-lesson-status-${l.lesson_id}`}>{l.status}</span>}
                <span className="text-xs text-zinc-500 w-16 text-right">{l.est_min} min</span>
              </div>
            ))}
          </div>
        ))}
      </section>
      {c.is_admin && <AdminPanel c={c} reload={load} />}
      <Professor courseId={c.course_id} canUse={!!user && (c.enrolled || c.is_admin)} />
    </Shell>
  );
}
