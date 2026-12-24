import React, { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { toast } from 'sonner';
import { Check, X as XIcon } from 'lucide-react';
import { useAuth } from '../App';
import { call } from '../components/gm/common';
import { Shell } from '../components/svc/Shell';
import { Professor, Md } from '../components/wsti/Professor';

const btn = 'h-9 px-4 border border-white/30 text-[11px] uppercase tracking-[0.2em] hover:bg-white hover:text-black transition-colors';

const Quiz = ({ les }) => {
  const [ans, setAns] = useState({});
  const [res, setRes] = useState(null);
  const check = () => call(`/institute/lessons/${les.lesson_id}/check`, 'POST', { answers: ans }).then(setRes).catch((e) => toast.error(e.message));
  const byId = Object.fromEntries((res?.results || []).map((r) => [r.id, r]));
  return (
    <section className="mt-14 border-t border-white/20 pt-8" data-testid="wsti-quiz">
      <h2 className="text-xl font-semibold">Knowledge check</h2>
      {les.questions.map((q, i) => {
        const r = byId[q.id];
        return (
          <div key={q.id} className="mt-8" data-testid={`wsti-q-${q.id}`}>
            <p className="text-white">{i + 1}. {q.question}</p>
            <div className="mt-3 space-y-2">
              {Object.entries(q.options).map(([k, v]) => (
                <label key={k} className={`flex gap-3 items-start p-3 border cursor-pointer text-sm transition-colors ${ans[q.id] === k ? 'border-white bg-white/5' : 'border-white/15'} ${r && k === r.correct ? 'border-white' : ''}`}>
                  <input type="radio" name={q.id} disabled={!!res} checked={ans[q.id] === k} onChange={() => setAns({ ...ans, [q.id]: k })} data-testid={`wsti-q-${q.id}-${k}`} />
                  <span><b>{k}.</b> {v}</span>
                </label>
              ))}
            </div>
            {r && (
              <div className="mt-3 text-sm border-l-2 border-white/40 pl-4 space-y-1" data-testid={`wsti-q-result-${q.id}`}>
                <p className="flex items-center gap-2 text-white">{r.is_correct ? <Check className="w-4 h-4" /> : <XIcon className="w-4 h-4" />}{r.is_correct ? 'Correct' : `Correct answer: ${r.correct}`}</p>
                <p className="text-zinc-300">{r.explanation}</p>
                {r.why_wrong && <p className="text-zinc-400">Why {r.picked} is wrong: {r.why_wrong}</p>}
                {!r.is_correct && r.remediation && <p className="text-zinc-500">Review: {r.remediation}</p>}
              </div>
            )}
          </div>
        );
      })}
      {!res && <button type="button" onClick={check} disabled={Object.keys(ans).length < les.questions.length} className="mt-8 bg-white text-black h-11 px-8 text-[11px] uppercase tracking-[0.3em] font-semibold disabled:opacity-40" data-testid="wsti-quiz-submit">Check my answers</button>}
      {res && (
        <div className="mt-8 flex flex-wrap items-center gap-4" data-testid="wsti-quiz-score">
          <p className="text-2xl font-semibold">{res.score} / {res.total}</p>
          <button type="button" className={btn} onClick={() => { setRes(null); setAns({}); }} data-testid="wsti-quiz-retry">Try again</button>
          {res.counts_for_certificate === false && <p className="text-xs text-zinc-300 w-full" data-testid="wsti-quiz-not-counted">This retake came within {res.retry_minutes} minutes of your last attempt, so it is practice only and does not count toward your certificate.</p>}
          <p className="text-xs text-zinc-500 w-full">{res.note}</p>
        </div>
      )}
    </section>
  );
};

const AdminTools = ({ les, reload }) => {
  const [edit, setEdit] = useState(false);
  const [f, setF] = useState({ title: les.title, student_md: les.student_md, instructor_md: les.instructor_md || '' });
  const act = (a) => call(`/institute/admin/lessons/${les.lesson_id}/${a}`, 'POST').then(() => { toast.success(a === 'approve' ? 'Approved — students can now see it' : 'Moved back to draft'); reload(); }).catch((e) => toast.error(e.message));
  const save = () => call(`/institute/admin/lessons/${les.lesson_id}`, 'PUT', f).then(() => { toast.success('Saved as draft'); setEdit(false); reload(); }).catch((e) => toast.error(e.message));
  return (
    <section className="mt-14 border border-white/20 p-5 space-y-4" data-testid="wsti-lesson-admin">
      <p className="text-[10px] uppercase tracking-[0.3em] text-zinc-400">Admin · review</p>
      <div className="flex flex-wrap gap-2">
        {les.status !== 'approved' ? <button type="button" className={btn} onClick={() => act('approve')} data-testid="wsti-approve">Approve for students</button> : <button type="button" className={btn} onClick={() => act('unpublish')} data-testid="wsti-unpublish">Unpublish</button>}
        <button type="button" className={btn} onClick={() => setEdit(!edit)} data-testid="wsti-edit-toggle">{edit ? 'Cancel edit' : 'Edit lesson'}</button>
      </div>
      {edit && (
        <div className="space-y-3">
          <input value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} className="w-full bg-black border border-white/20 h-10 px-3 text-sm" data-testid="wsti-edit-title" />
          <textarea rows={16} value={f.student_md} onChange={(e) => setF({ ...f, student_md: e.target.value })} className="w-full bg-black border border-white/20 p-3 font-mono text-xs" data-testid="wsti-edit-student" />
          <textarea rows={8} value={f.instructor_md} onChange={(e) => setF({ ...f, instructor_md: e.target.value })} className="w-full bg-black border border-white/20 p-3 font-mono text-xs" data-testid="wsti-edit-instructor" />
          <button type="button" className={btn} onClick={save} data-testid="wsti-edit-save">Save draft</button>
        </div>
      )}
      <details><summary className="cursor-pointer text-sm" data-testid="wsti-instructor-toggle">Instructor guide & answer key</summary>
        <div className="mt-4"><Md>{les.instructor_md}</Md></div>
        <div className="mt-6 text-xs space-y-3">{(les.answer_key || []).map((q) => <p key={q.id}><b>{q.id}</b> · {q.answer} · {q.explanation} <span className="text-zinc-500">({q.difficulty}; {q.source})</span></p>)}</div>
      </details>
    </section>
  );
};

export default function InstituteLesson() {
  const { lessonId } = useParams();
  const { user } = useAuth();
  const [les, setLes] = useState(null);
  const [err, setErr] = useState('');
  const load = useCallback(() => call(`/institute/lessons/${lessonId}`).then(setLes).catch((e) => setErr(e.message)), [lessonId]);
  useEffect(() => { load(); }, [load]);
  return (
    <Shell testid="wsti-lesson-page">
      {err && <p className="border border-white/30 p-4" data-testid="wsti-lesson-error">{err}</p>}
      {les && (
        <article className="max-w-3xl">
          <Link to={`/institute/course/${les.course_id}`} className="text-[10px] uppercase tracking-[0.3em] text-zinc-500 hover:text-white" data-testid="wsti-lesson-back">← Back to course</Link>
          {les.draft_notice && <p className="mt-6 border border-white/40 px-4 py-2 text-xs uppercase tracking-[0.2em]" data-testid="wsti-draft-notice">{les.draft_notice}</p>}
          <div className="mt-8" data-testid="wsti-lesson-body"><Md>{les.student_md}</Md></div>
          {les.sources?.length > 0 && <p className="text-xs text-zinc-500 mt-8">Sources: {les.sources.map((s) => `${s.title} (${s.url}, checked ${s.checked}${s.section ? `, ${s.section}` : ''})`).join('; ')}</p>}
          {les.questions?.length > 0 && <Quiz les={les} />}
          {les.answer_key && <AdminTools les={les} reload={load} />}
        </article>
      )}
      {les && <Professor courseId={les.course_id} lessonId={les.lesson_id} canUse={!!user} />}
    </Shell>
  );
}
