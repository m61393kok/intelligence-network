import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { toast } from 'sonner';
import { call } from '../components/gm/common';
import { Shell } from '../components/svc/Shell';

const btn = 'h-9 px-4 border border-white/30 text-[11px] uppercase tracking-[0.2em] hover:bg-white hover:text-black transition-colors disabled:opacity-40';

export default function InstituteReview() {
  const [rows, setRows] = useState(null);
  const [sel, setSel] = useState(new Set());
  const [busy, setBusy] = useState(false);
  const load = useCallback(() => call('/institute/admin/review-queue').then((d) => { setRows(d.lessons); setSel(new Set()); }).catch((e) => toast.error(e.message)), []);
  useEffect(() => { load(); }, [load]);
  const toggle = (ids, on) => setSel((s) => { const n = new Set(s); ids.forEach((i) => (on ? n.add(i) : n.delete(i))); return n; });
  const approve = () => {
    setBusy(true);
    call('/institute/admin/review-queue/approve', 'POST', { lesson_ids: [...sel] }).then((r) => { toast.success(`${r.approved.length} lesson${r.approved.length === 1 ? '' : 's'} approved and published`); load(); }).catch((e) => toast.error(e.message)).finally(() => setBusy(false));
  };
  const groups = (rows || []).reduce((g, r) => { (g[r.course_id] ||= { title: r.course_title, items: [] }).items.push(r); return g; }, {});
  return (
    <Shell testid="wsti-review-page">
      <Link to="/institute" className="text-[10px] uppercase tracking-[0.3em] text-zinc-500 hover:text-white" data-testid="wsti-review-back">← Wall Street Terminal Institute</Link>
      <h1 className="text-4xl sm:text-5xl font-bold tracking-tight mt-6">Course review queue</h1>
      <p className="text-zinc-400 mt-4 max-w-2xl">Every lesson waiting for approval. Open a lesson to read it in full; approving publishes it to enrolled students.</p>
      <div className="sticky top-16 z-10 bg-black/90 backdrop-blur py-4 mt-8 flex flex-wrap gap-3 items-center border-b border-white/10">
        <span className="font-mono text-sm" data-testid="wsti-review-count">{rows ? `${rows.length} waiting · ${sel.size} selected` : 'Loading…'}</span>
        <button type="button" className={btn} disabled={!rows?.length} onClick={() => toggle(rows.map((r) => r.lesson_id), sel.size !== rows.length)} data-testid="wsti-review-select-all">{rows && sel.size === rows.length && rows.length ? 'Clear selection' : 'Select all'}</button>
        <button type="button" className="h-9 px-5 bg-white text-black text-[11px] uppercase tracking-[0.2em] font-semibold disabled:opacity-40" disabled={!sel.size || busy} onClick={approve} data-testid="wsti-review-approve">{busy ? 'Approving…' : `Approve ${sel.size || ''} selected`}</button>
      </div>
      {rows && !rows.length && <p className="text-zinc-500 mt-10" data-testid="wsti-review-empty">Nothing waiting — every lesson has been reviewed.</p>}
      {Object.entries(groups).map(([cid, g]) => (
        <section key={cid} className="mt-10" data-testid={`wsti-review-course-${cid}`}>
          <div className="flex items-center gap-3 border-b border-white/15 pb-2">
            <input type="checkbox" checked={g.items.every((i) => sel.has(i.lesson_id))} onChange={(e) => toggle(g.items.map((i) => i.lesson_id), e.target.checked)} className="accent-white" data-testid={`wsti-review-course-check-${cid}`} />
            <Link to={`/institute/course/${cid}`} className="font-semibold hover:underline">{g.title}</Link>
            <span className="text-xs text-zinc-500">{g.items.length} draft{g.items.length === 1 ? '' : 's'}</span>
          </div>
          {g.items.map((r) => (
            <label key={r.lesson_id} className="flex items-center gap-3 py-3 border-b border-white/5 text-sm cursor-pointer hover:bg-white/5 px-1" data-testid={`wsti-review-row-${r.lesson_id}`}>
              <input type="checkbox" checked={sel.has(r.lesson_id)} onChange={(e) => toggle([r.lesson_id], e.target.checked)} className="accent-white" data-testid={`wsti-review-check-${r.lesson_id}`} />
              <span className="font-mono text-xs text-zinc-500 w-28 shrink-0">{r.lesson_id}</span>
              <span className="flex-1 min-w-0 truncate">{r.title}</span>
              <span className="text-xs text-zinc-500 hidden md:inline">{r.words.toLocaleString()} words · {r.question_count} questions · {r.created_by === 'WSTI seed' ? 'seed' : 'AI builder'}</span>
              <Link to={`/institute/lesson/${r.lesson_id}`} onClick={(e) => e.stopPropagation()} className="text-[10px] uppercase tracking-[0.2em] underline underline-offset-4" data-testid={`wsti-review-open-${r.lesson_id}`}>Read</Link>
            </label>
          ))}
        </section>
      ))}
    </Shell>
  );
}
