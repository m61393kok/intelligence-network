import React, { useCallback, useEffect, useState } from 'react';
import { toast } from 'sonner';
import { Plus, Trash2 } from 'lucide-react';
import { call } from './api';

const blankStep = (day) => ({ day_offset: day, subject: '', body: '' });

const Builder = ({ onSaved }) => {
  const [name, setName] = useState('');
  const [steps, setSteps] = useState([blankStep(0), blankStep(4)]);
  const set = (i, k, v) => setSteps(steps.map((s, j) => (j === i ? { ...s, [k]: v } : s)));
  const save = async () => {
    try { await call('/crm/sequences', 'POST', { name, steps: steps.map((s) => ({ ...s, day_offset: Number(s.day_offset) })) }); setName(''); setSteps([blankStep(0), blankStep(4)]); toast.success('Sequence saved'); onSaved(); }
    catch (e) { toast.error(e.message); }
  };
  return (
    <div className="border border-white/10 p-4 space-y-3" data-testid="seq-builder">
      <input value={name} onChange={(e) => setName(e.target.value)} placeholder="Sequence name (e.g. Seed intro)" className="w-full bg-black border border-white/20 h-9 px-2 text-xs" data-testid="seq-name" />
      {steps.map((s, i) => (
        <div key={i} className="grid sm:grid-cols-[6rem_1fr] gap-2 text-xs" data-testid={`seq-step-${i}`}>
          <label className="flex items-center gap-1 text-zinc-500">Day <input type="number" min="0" max="90" value={s.day_offset} onChange={(e) => set(i, 'day_offset', e.target.value)} className="w-12 bg-black border border-white/20 h-8 px-1 font-mono text-white" data-testid={`seq-step-day-${i}`} /></label>
          <div className="space-y-1">
            <input value={s.subject} onChange={(e) => set(i, 'subject', e.target.value)} placeholder="Subject" className="w-full bg-black border border-white/20 h-8 px-2" data-testid={`seq-step-subject-${i}`} />
            <textarea value={s.body} onChange={(e) => set(i, 'body', e.target.value)} rows={3} placeholder="Email text (plain text; replies go to your email)" className="w-full bg-black border border-white/20 p-2" data-testid={`seq-step-body-${i}`} />
          </div>
        </div>
      ))}
      <div className="flex gap-3">
        {steps.length < 6 && <button type="button" onClick={() => setSteps([...steps, blankStep(Number(steps[steps.length - 1].day_offset) + 4)])} className="text-xs underline flex items-center gap-1" data-testid="seq-add-step"><Plus size={11} />Add follow-up</button>}
        <button type="button" onClick={save} disabled={!name.trim()} className="ml-auto bg-white text-black px-4 h-9 text-[11px] uppercase tracking-[0.2em] font-semibold disabled:opacity-30" data-testid="seq-save">Save sequence</button>
      </div>
    </div>
  );
};

const MeetingForm = ({ approved, onDone }) => {
  const [f, setF] = useState({ provider_id: '', starts_at: '', duration_min: 30, location: '', agenda: '' });
  const submit = async () => {
    try { await call(`/crm/meetings/${f.provider_id}`, 'POST', { ...f, starts_at: new Date(f.starts_at).toISOString(), duration_min: Number(f.duration_min) }); toast.success('Meeting scheduled — both sides were emailed'); onDone(); }
    catch (e) { toast.error(e.message); }
  };
  return (
    <div className="grid sm:grid-cols-2 gap-2 text-xs border border-white/10 p-4" data-testid="meeting-form">
      <select value={f.provider_id} onChange={(e) => setF({ ...f, provider_id: e.target.value })} className="bg-black border border-white/20 h-9 px-2" data-testid="meeting-provider">
        <option value="">Investor (approved introductions)</option>{approved.map((p) => <option key={p.provider_id} value={p.provider_id}>{p.name}</option>)}
      </select>
      <input type="datetime-local" value={f.starts_at} onChange={(e) => setF({ ...f, starts_at: e.target.value })} className="bg-black border border-white/20 h-9 px-2" data-testid="meeting-start" />
      <input value={f.location} onChange={(e) => setF({ ...f, location: e.target.value })} placeholder="Video link or address" className="bg-black border border-white/20 h-9 px-2" data-testid="meeting-location" />
      <select value={f.duration_min} onChange={(e) => setF({ ...f, duration_min: e.target.value })} className="bg-black border border-white/20 h-9 px-2" data-testid="meeting-duration">
        {[15, 30, 45, 60, 90].map((m) => <option key={m} value={m}>{m} minutes</option>)}
      </select>
      <textarea value={f.agenda} onChange={(e) => setF({ ...f, agenda: e.target.value })} rows={2} placeholder="Agenda" className="sm:col-span-2 bg-black border border-white/20 p-2" data-testid="meeting-agenda" />
      <button type="button" disabled={!f.provider_id || !f.starts_at || f.location.length < 2} onClick={submit} className="bg-white text-black h-9 uppercase tracking-[0.2em] text-[11px] font-semibold disabled:opacity-30 sm:w-fit px-4" data-testid="meeting-submit">Schedule & email both</button>
    </div>
  );
};

export const DealOutreach = () => {
  const [d, setD] = useState(null);
  const [approved, setApproved] = useState([]);
  const [meetings, setMeetings] = useState([]);
  const load = useCallback(() => Promise.all([call('/crm/sequences'), call('/vault/matches'), call('/crm/meetings')]).then(([s, v, m]) => {
    setD(s); setApproved(v.matches.filter((x) => x.intro_status === 'approved')); setMeetings(m.meetings);
  }).catch((e) => toast.error(e.message)), []);
  useEffect(() => { load(); }, [load]);
  const enroll = (seq, pid) => call(`/crm/sequences/${seq}/enroll/${pid}`, 'POST').then(() => { toast.success('Enrolled — first email goes out shortly'); load(); }).catch((e) => toast.error(e.message));
  if (!d) return null;
  return (
    <div className="space-y-10" data-testid="deal-outreach">
      <section>
        <h3 className="text-[10px] uppercase tracking-[0.4em] text-zinc-500 mb-3">Email sequences</h3>
        <p className="text-xs text-zinc-500 mb-4">Sequences email investors only after Wall Street Terminal approves the introduction. Each email carries an unsubscribe link and replies go straight to you. Stop a sequence when they reply.</p>
        <Builder onSaved={load} />
        <div className="mt-4 space-y-3">
          {d.sequences.map((s) => (
            <div key={s.sequence_id} className="border border-white/10 p-3 text-xs flex flex-wrap items-center gap-3" data-testid={`seq-${s.sequence_id}`}>
              <span className="text-white text-sm">{s.name}</span><span className="text-zinc-500">{s.steps.length} emails · days {s.steps.map((x) => x.day_offset).join(', ')}</span>
              <select defaultValue="" onChange={(e) => { if (e.target.value) enroll(s.sequence_id, e.target.value); e.target.value = ''; }} className="ml-auto bg-black border border-white/20 h-8" data-testid={`seq-enroll-${s.sequence_id}`}>
                <option value="">{approved.length ? 'Enroll an investor…' : 'No approved introductions yet'}</option>{approved.map((p) => <option key={p.provider_id} value={p.provider_id}>{p.name}</option>)}
              </select>
              <button type="button" onClick={() => window.confirm('Delete this sequence and stop its emails?') && call(`/crm/sequences/${s.sequence_id}`, 'DELETE').then(load)} aria-label="Delete sequence" className="text-zinc-500"><Trash2 size={12} /></button>
            </div>
          ))}
        </div>
        {d.enrollments.length > 0 && (
          <div className="mt-4 border-t border-white/10 pt-3 space-y-1 text-xs" data-testid="seq-enrollments">
            {d.enrollments.map((e) => (
              <div key={e.enrollment_id} className="flex flex-wrap gap-3" data-testid={`enrollment-${e.enrollment_id}`}>
                <span>{e.provider} · {e.sequence}</span><span className="text-zinc-500">{e.sent.length} sent · {e.status}{e.stop_reason ? ` (${e.stop_reason})` : ''}</span>
                {e.status === 'active' && <button type="button" onClick={() => call(`/crm/enrollments/${e.enrollment_id}/stop`, 'POST').then(load)} className="ml-auto underline" data-testid={`enrollment-stop-${e.enrollment_id}`}>They replied · stop</button>}
              </div>
            ))}
          </div>
        )}
      </section>
      <section>
        <h3 className="text-[10px] uppercase tracking-[0.4em] text-zinc-500 mb-3">Meetings</h3>
        <MeetingForm approved={approved} onDone={load} />
        <div className="mt-3 space-y-1 text-xs" data-testid="meeting-list">
          {meetings.map((m) => (
            <div key={m.meeting_id} className="flex flex-wrap gap-3 border-b border-white/5 py-1" data-testid={`meeting-${m.meeting_id}`}>
              <span>{new Date(m.starts_at).toLocaleString()} · {m.provider}</span><span className="text-zinc-500">{m.duration_min} min · {m.location} · {m.status}</span>
              {m.status === 'scheduled' && <button type="button" onClick={() => call(`/crm/meetings/${m.meeting_id}/cancel`, 'POST').then(load)} className="ml-auto underline text-zinc-400" data-testid={`meeting-cancel-${m.meeting_id}`}>Cancel</button>}
            </div>
          ))}
        </div>
      </section>
    </div>
  );
};
