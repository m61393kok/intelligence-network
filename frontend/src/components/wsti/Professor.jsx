import React, { useEffect, useRef, useState } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { GraduationCap, Loader2, Send, X } from 'lucide-react';
import { call } from '../gm/common';

export const Md = ({ children }) => (
  <div className="wsti-md">
    <ReactMarkdown remarkPlugins={[remarkGfm]}>{children || ''}</ReactMarkdown>
  </div>
);

export const Professor = ({ courseId, lessonId, canUse }) => {
  const [open, setOpen] = useState(false);
  const [sid, setSid] = useState(null);
  const [msgs, setMsgs] = useState([]);
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const end = useRef(null);
  useEffect(() => { if (open && canUse) call(`/institute/professor/${courseId}`).then((d) => { setSid(d.session_id); setMsgs(d.messages); }).catch(() => {}); }, [open, canUse, courseId]);
  useEffect(() => { end.current?.scrollIntoView({ behavior: 'smooth' }); }, [msgs, busy]);
  const send = (e) => {
    e.preventDefault();
    const m = text.trim();
    if (!m || busy) return;
    setText('');
    setMsgs((x) => [...x, { role: 'user', text: m }]);
    setBusy(true);
    call('/institute/professor', 'POST', { course_id: courseId, lesson_id: lessonId || null, session_id: sid, message: m })
      .then((r) => { setSid(r.session_id); setMsgs((x) => [...x, { role: 'professor', text: r.answer }]); })
      .catch((err) => setMsgs((x) => [...x, { role: 'professor', text: `⚠ ${err.message}`, error: true }])).finally(() => setBusy(false));
  };
  return (
    <>
      <button type="button" onClick={() => setOpen(!open)} className="fixed bottom-6 right-6 z-40 bg-white text-black h-12 px-5 flex items-center gap-2 text-[11px] uppercase tracking-[0.25em] font-semibold shadow-2xl hover:scale-[1.03] transition-transform" data-testid="wsti-professor-toggle">
        <GraduationCap className="w-4 h-4" />{open ? 'Close' : 'Ask the AI Professor'}
      </button>
      {open && (
        <div className="fixed bottom-20 right-6 z-40 w-[min(26rem,calc(100vw-3rem))] h-[min(36rem,calc(100vh-8rem))] bg-black border border-white/25 flex flex-col shadow-2xl" data-testid="wsti-professor">
          <div className="flex items-center justify-between px-4 h-12 border-b border-white/15">
            <p className="text-sm font-semibold">AI Professor · 24/7</p>
            <button type="button" onClick={() => setOpen(false)} aria-label="Close" data-testid="wsti-professor-close"><X className="w-4 h-4" /></button>
          </div>
          {!canUse && <p className="p-5 text-sm text-zinc-400" data-testid="wsti-professor-locked">Sign in and enroll in this course to ask the AI Professor questions any time.</p>}
          {canUse && (
            <>
              <div className="flex-1 overflow-y-auto p-4 space-y-4 text-sm" data-testid="wsti-professor-messages">
                {!msgs.length && <p className="text-zinc-500">Ask anything about this {lessonId ? 'lesson' : 'course'} — a definition, a calculation, why an answer is wrong, or a quick practice question.</p>}
                {msgs.map((m, i) => (
                  <div key={i} className={m.role === 'user' ? 'ml-8 bg-white text-black p-3' : `mr-4 border border-white/15 p-3 ${m.error ? 'text-zinc-400' : ''}`} data-testid={`wsti-professor-msg-${i}`}>
                    {m.role === 'user' ? m.text : <Md>{m.text}</Md>}
                  </div>
                ))}
                {busy && <p className="text-zinc-500 flex items-center gap-2" data-testid="wsti-professor-thinking"><Loader2 className="w-3 h-3 animate-spin" />The professor is thinking…</p>}
                <div ref={end} />
              </div>
              <form onSubmit={send} className="border-t border-white/15 p-3 flex gap-2">
                <input value={text} onChange={(e) => setText(e.target.value)} placeholder="Ask a question…" maxLength={4000} className="flex-1 bg-black border border-white/20 h-10 px-3 text-sm focus:border-white outline-none" data-testid="wsti-professor-input" />
                <button type="submit" disabled={busy || !text.trim()} className="bg-white text-black w-10 h-10 flex items-center justify-center disabled:opacity-40" aria-label="Send" data-testid="wsti-professor-send"><Send className="w-4 h-4" /></button>
              </form>
              <p className="px-3 pb-2 text-[10px] text-zinc-600">Education only — not investment, tax or legal advice.</p>
            </>
          )}
        </div>
      )}
    </>
  );
};
