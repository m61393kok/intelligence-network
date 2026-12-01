import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Card, CardContent, CardHeader, CardTitle } from '../ui/card';
import { Button } from '../ui/button';
import { Textarea } from '../ui/textarea';
import { toast } from 'sonner';
import { MessageSquare, Loader2, X } from 'lucide-react';

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;
const opts = { credentials: 'include' };

const StatusTag = ({ q }) => (
  q.status === 'answered'
    ? <Link to={`/episode/${q.episode_id}`} className="text-[10px] uppercase tracking-[0.2em] bg-white text-black px-2 py-0.5 shrink-0" data-testid={`question-answered-${q.question_id}`}>Answered · listen</Link>
    : <span className="text-[10px] uppercase tracking-[0.2em] border border-white/30 text-zinc-300 px-2 py-0.5 shrink-0">{q.status === 'dismissed' ? 'Not selected' : q.status === 'approved' ? 'Up next Friday' : 'Awaiting review'}</span>
);

const AdminQueue = () => {
  const [items, setItems] = useState([]);
  const load = useCallback(() => fetch(`${API}/questions`, opts).then((r) => r.json()).then((d) => setItems(d.questions || [])).catch(() => {}), []);
  useEffect(() => { load(); }, [load]);
  const dismiss = async (id) => { await fetch(`${API}/questions/${id}`, { ...opts, method: 'DELETE' }); load(); };
  const approve = async (id) => { await fetch(`${API}/questions/${id}/approve`, { ...opts, method: 'POST' }); load(); };
  return (
    <div className="mt-5 border-t border-white/10 pt-4" data-testid="questions-admin-queue">
      <p className="text-[10px] uppercase tracking-[0.3em] text-zinc-500 mb-2">Question queue ({items.length}) · only approved questions are answered on Friday (3 oldest)</p>
      {items.map((q) => (
        <div key={q.question_id} className="flex items-start gap-3 py-2 border-b border-white/5 text-sm">
          <span className="text-white font-semibold shrink-0">{q.first_name}</span>
          <span className="text-zinc-300 flex-1 min-w-0">{q.question}</span>
          {q.status === 'pending'
            ? <button onClick={() => approve(q.question_id)} data-testid={`question-approve-${q.question_id}`} className="text-[10px] uppercase tracking-[0.2em] border border-white/40 text-white px-2 py-0.5 hover:bg-white hover:text-black shrink-0">Approve</button>
            : <span className="text-[10px] uppercase tracking-[0.2em] bg-white text-black px-2 py-0.5 shrink-0">Approved</span>}
          <button onClick={() => dismiss(q.question_id)} data-testid={`question-dismiss-${q.question_id}`} className="text-zinc-300 hover:text-white shrink-0" title="Dismiss"><X className="w-4 h-4" /></button>
        </div>
      ))}
      {!items.length && <p className="text-xs text-zinc-500">No questions waiting.</p>}
    </div>
  );
};

export const QuestionsCard = ({ isAdmin }) => {
  const [eligible, setEligible] = useState(false);
  useEffect(() => { fetch(`${API}/alerts/settings`, opts).then((r) => r.json()).then((d) => setEligible(!!d.eligible)).catch(() => {}); }, []);
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [mine, setMine] = useState([]);
  const load = useCallback(() => fetch(`${API}/questions/mine`, opts).then((r) => r.json()).then((d) => setMine(d.questions || [])).catch(() => {}), []);
  useEffect(() => { if (eligible) load(); }, [eligible, load]);
  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      const res = await fetch(`${API}/questions`, { ...opts, method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ question: text }) });
      const d = await res.json();
      if (!res.ok) throw new Error(typeof d.detail === 'string' ? d.detail : 'Questions need 10–280 characters');
      setText(''); toast.success('Sent — once approved, Alex & Sophie may answer it on Friday'); load();
    } catch (err) { toast.error(err.message); } finally { setBusy(false); }
  };
  return (
    <Card className="bg-card border-white/10" data-testid="questions-card">
      <CardHeader className="pb-2"><CardTitle className="text-white uppercase tracking-[0.2em] text-xs flex items-center gap-2"><MessageSquare className="w-4 h-4" />Ask Alex & Sophie</CardTitle></CardHeader>
      <CardContent>
        {eligible ? (
          <>
            <form onSubmit={submit} className="space-y-2">
              <Textarea value={text} onChange={(e) => setText(e.target.value.slice(0, 280))} placeholder="What should the hosts break down in this Friday's Weekly Wrap?" data-testid="question-input" className="bg-black border-white/10 text-white min-h-[80px]" />
              <div className="flex items-center justify-between">
                <span className="text-[11px] font-mono text-zinc-500">{text.length}/280 · 3 per week</span>
                <Button type="submit" disabled={busy || text.trim().length < 10} data-testid="question-submit-btn" className="rounded-none bg-white text-black hover:bg-zinc-200 uppercase tracking-[0.2em] text-xs h-9">
                  {busy ? <Loader2 className="w-4 h-4 animate-spin" /> : 'Send question'}
                </Button>
              </div>
            </form>
            {mine.length > 0 && (
              <div className="mt-4" data-testid="my-questions">
                {mine.map((q) => (
                  <div key={q.question_id} className="flex items-start justify-between gap-3 py-2 border-b border-white/5 text-sm">
                    <span className="text-zinc-300 min-w-0">{q.question}</span><StatusTag q={q} />
                  </div>
                ))}
              </div>
            )}
          </>
        ) : (
          <div className="flex flex-wrap items-center justify-between gap-3 text-sm">
            <span className="text-zinc-400">Members can send questions the hosts answer in the Friday Weekly Wrap.</span>
            <Link to="/membership" data-testid="questions-upgrade-link" className="text-xs uppercase tracking-[0.2em] bg-white text-black px-3 py-2 hover:bg-zinc-200">Unlock</Link>
          </div>
        )}
        {isAdmin && <AdminQueue />}
      </CardContent>
    </Card>
  );
};
