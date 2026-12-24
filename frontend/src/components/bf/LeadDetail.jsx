import React, { useEffect, useState } from 'react';
import { toast } from 'sonner';
import { Copy, ExternalLink, Wand2, Check } from 'lucide-react';
import { call } from '../gm/common';
import { inp } from '../svc/Shell';

const STAGES = ['new', 'contacted', 'replied', 'meeting', 'proposal', 'won', 'lost', 'archived'];
const FIELDS = [['full_name', 'Name'], ['author', 'Username'], ['company', 'Company'], ['position', 'Position'], ['country', 'Country'], ['city', 'City'], ['industry', 'Industry'],
  ['contact_email', 'Public email'], ['phone', 'Phone'], ['website', 'Website'], ['author_url', 'Profile'], ['published_at', 'Published'], ['requested', 'Requested'],
  ['budget_text', 'Budget'], ['urgency_label', 'Urgency']];
const DRAFTS = [['email_subject', 'Email subject', 1], ['email', 'Email introduction', 7], ['linkedin', 'LinkedIn message', 3], ['social_reply', 'Social media reply', 3], ['follow_up', 'Follow-up', 5], ['proposal', 'Proposal outline', 6]];
const btn = 'inline-flex items-center gap-2 border border-white/30 px-3 h-9 text-[11px] uppercase tracking-[0.15em] hover:bg-white hover:text-black transition-colors disabled:opacity-40';

const Outreach = ({ lead, onChange }) => {
  const [o, setO] = useState(lead.outreach || null);
  const [busy, setBusy] = useState(false);
  const gen = () => { setBusy(true); call(`/buyer-finder/leads/${lead.lead_id}/outreach`, 'POST').then(setO).catch((e) => toast.error(e.message)).finally(() => setBusy(false)); };
  const save = (approve) => {
    const body = Object.fromEntries(['email_subject', 'email', 'linkedin', 'social_reply', 'follow_up', 'proposal'].map((k) => [k, o[k] || '']));
    call(`/buyer-finder/leads/${lead.lead_id}/outreach`, 'PUT', { ...body, approve }).then((r) => {
      setO(r);
      onChange();
      if (r.gmail_draft) toast.success('Approved — saved as a Gmail draft', { action: { label: 'Open Gmail', onClick: () => window.open(r.gmail_draft.url, '_blank') } });
      else if (r.gmail_draft_error) toast.error(`Approved, but the Gmail draft failed: ${r.gmail_draft_error}`);
      else toast.success(approve ? 'Approved — ready to send' : 'Draft saved');
    }).catch((e) => toast.error(e.message));
  };
  const draft = () => call(`/buyer-finder/leads/${lead.lead_id}/gmail-draft`, 'POST').then((r) => { setO({ ...o, gmail_draft_id: r.draft_id }); toast.success('Saved to Gmail drafts'); window.open(r.url, '_blank'); }).catch((e) => toast.error(e.message));
  if (!o) return <button type="button" onClick={gen} disabled={busy} className={btn} data-testid="bf-outreach-generate"><Wand2 className="w-3.5 h-3.5" />{busy ? 'Writing…' : 'Write outreach drafts'}</button>;
  const approved = !!o.approved_at;
  return (
    <div className="space-y-3" data-testid="bf-outreach">
      {DRAFTS.map(([k, label, rows]) => (
        <label key={k} className="block">
          <span className="flex items-center justify-between text-[10px] uppercase tracking-[0.25em] text-zinc-500 mb-1">{label}
            <button type="button" onClick={() => { navigator.clipboard?.writeText(o[k] || ''); toast.success('Copied'); }} className="text-zinc-400 hover:text-white" data-testid={`bf-copy-${k}`}><Copy className="w-3 h-3" /></button>
          </span>
          <textarea rows={rows} value={o[k] || ''} onChange={(e) => setO({ ...o, [k]: e.target.value, approved_at: null })} className={`${inp} h-auto py-2 text-xs`} data-testid={`bf-draft-${k}`} />
        </label>
      ))}
      <div className="flex flex-wrap gap-2">
        <button type="button" onClick={() => save(false)} className={btn} data-testid="bf-outreach-save">Save draft</button>
        <button type="button" onClick={() => save(true)} className={`${btn} bg-white text-black`} data-testid="bf-outreach-approve"><Check className="w-3.5 h-3.5" />Approve</button>
        <button type="button" onClick={gen} disabled={busy} className={btn} data-testid="bf-outreach-regenerate">{busy ? 'Writing…' : 'Rewrite'}</button>
        {approved && lead.contact_email && <button type="button" onClick={draft} className={btn} data-testid="bf-gmail-draft">{o.gmail_draft_id ? 'Update Gmail draft' : 'Save as Gmail draft'}</button>}
        <button type="button" className={btn} onClick={() => call(`/buyer-finder/leads/${lead.lead_id}/booking-link`, 'POST').then((r) => { navigator.clipboard?.writeText(r.url); toast.success('Booking link copied', { description: r.url }); }).catch((e) => toast.error(e.message))} data-testid="bf-booking-link">Copy booking link</button>
        {o.follow_up_draft_id && <span className="text-xs text-white flex items-center gap-1" data-testid="bf-followup-draft"><Check className="w-3 h-3" />Follow-up saved to Gmail drafts {new Date(o.follow_up_draft_at).toLocaleDateString()}</span>}
        {o.gmail_draft_id && <a className={btn} href="https://mail.google.com/mail/u/0/#drafts" target="_blank" rel="noreferrer" data-testid="bf-gmail-open">Open Gmail drafts</a>}
        {approved && lead.contact_email && <a className={btn} href={`mailto:${lead.contact_email}?subject=${encodeURIComponent(o.email_subject)}&body=${encodeURIComponent(o.email)}`} data-testid="bf-send-email">Open in email</a>}
      </div>
      <p className="text-[11px] text-zinc-500" data-testid="bf-outreach-note">{approved ? `Approved ${new Date(o.approved_at).toLocaleString()}. Nothing is sent automatically — send it yourself, then mark the lead as contacted.` : 'Nothing is sent automatically. Review, edit and approve first.'}</p>
    </div>
  );
};

const Replies = ({ leadId }) => {
  const [items, setItems] = useState(null);
  useEffect(() => { call(`/buyer-finder/leads/${leadId}/replies`).then((d) => setItems(d.replies)).catch(() => setItems([])); }, [leadId]);
  if (!items) return null;
  return (
    <div data-testid="bf-replies">
      <p className="text-[10px] uppercase tracking-[0.25em] text-zinc-500 mb-2">Replies from this prospect</p>
      {!items.length && <p className="text-xs text-zinc-600" data-testid="bf-replies-empty">No replies yet. Replies sent to your connected Gmail or Outlook from this lead's email appear here automatically.</p>}
      {items.map((r) => (
        <div key={r.reply_id} className="border border-white/10 p-3 mb-2" data-testid={`bf-reply-${r.reply_id}`}>
          <p className="text-xs text-zinc-500">{new Date(r.received_at).toLocaleString()} · {r.provider} · {r.subject}{r.automated && ' · automated message (stage not changed)'}</p>
          {r.summary && <p className="text-sm text-white mt-2" data-testid="bf-reply-summary">{r.summary}{r.sentiment && <span className="text-zinc-500"> · {r.sentiment}</span>}</p>}
          {r.next_step && <p className="text-xs text-zinc-300 mt-1">Next: {r.next_step}</p>}
          <details className="mt-2"><summary className="text-xs text-zinc-500 cursor-pointer">Full reply</summary><p className="text-xs text-zinc-300 whitespace-pre-wrap mt-2">{r.body}</p></details>
        </div>
      ))}
    </div>
  );
};

export const LeadDetail = ({ lead, onChange }) => {
  const [notes, setNotes] = useState(lead.notes || '');
  const patch = (body) => call(`/buyer-finder/leads/${lead.lead_id}`, 'PATCH', body).then(() => { onChange(); toast.success('Lead updated'); }).catch((e) => toast.error(e.message));
  return (
    <div className="space-y-6" data-testid="bf-lead-detail">
      <div className="flex flex-wrap items-center gap-3">
        <span className="text-3xl font-bold" data-testid="bf-detail-score">{lead.score}</span>
        <span className="text-[10px] uppercase tracking-[0.25em] border border-white/30 px-2 py-1">{lead.tier} lead</span>
        <a href={lead.post_url} target="_blank" rel="noreferrer" className="text-xs underline flex items-center gap-1" data-testid="bf-detail-source"><ExternalLink className="w-3 h-3" />Original post</a>
        {lead.deal_room
          ? <span className="text-xs text-white flex items-center gap-1" data-testid="bf-in-deal-room"><Check className="w-3 h-3" />In Deal Room · <a href="/match" className="underline">open</a></span>
          : <button type="button" className={btn} onClick={() => call(`/buyer-finder/leads/${lead.lead_id}/deal-room`, 'POST').then(() => { toast.success('Added to the Deal Room Buyers board'); onChange(); }).catch((e) => toast.error(e.message))} data-testid="bf-send-deal-room">Send to Deal Room</button>}
      </div>
      <p className="font-mono text-[11px] text-zinc-500">Intent {lead.breakdown.intent}/35 · Fit {lead.breakdown.fit}/25 · Urgency {lead.breakdown.urgency}/15 · Authority {lead.breakdown.authority}/15 · Recency {lead.breakdown.recency}/10</p>
      <blockquote className="border-l-2 border-white/40 pl-4 text-sm text-zinc-200" data-testid="bf-detail-evidence">“{lead.evidence || lead.title}”{!lead.evidence_verified && <span className="block text-[11px] text-zinc-500 mt-1">Quote could not be matched word-for-word to the post, so intent was capped.</span>}</blockquote>
      <dl className="grid grid-cols-2 gap-x-6 gap-y-2 text-sm">
        {FIELDS.map(([k, label]) => <React.Fragment key={k}><dt className="text-zinc-500">{label}</dt><dd className="text-white break-words" data-testid={`bf-detail-${k}`}>{lead[k] ? (String(lead[k]).startsWith('http') ? <a href={lead[k]} target="_blank" rel="noreferrer" className="underline">{lead[k]}</a> : lead[k]) : <span className="text-zinc-600">Not public</span>}</dd></React.Fragment>)}
      </dl>
      {lead.approach && <p className="text-sm text-zinc-300"><span className="text-zinc-500">Recommended approach: </span>{lead.approach}</p>}
      <div className="flex flex-wrap gap-2 items-end">
        <label><span className="block text-[10px] uppercase tracking-[0.25em] text-zinc-500 mb-1">Stage</span>
          <select value={lead.status} onChange={(e) => patch({ status: e.target.value })} className={`${inp} w-40`} data-testid="bf-detail-status">{STAGES.map((s) => <option key={s}>{s}</option>)}</select></label>
        <label><span className="block text-[10px] uppercase tracking-[0.25em] text-zinc-500 mb-1">Follow up on</span>
          <input type="date" defaultValue={(lead.follow_up_at || '').slice(0, 10)} onChange={(e) => e.target.value && patch({ follow_up_at: new Date(e.target.value).toISOString() })} className={`${inp} w-44`} data-testid="bf-detail-followup" /></label>
        {lead.follow_up_status === 'scheduled' && <button type="button" className={btn} onClick={() => patch({ follow_up_status: 'done' })} data-testid="bf-followup-done">Follow-up done</button>}
        <label><span className="block text-[10px] uppercase tracking-[0.25em] text-zinc-500 mb-1">Deal value (USD)</span>
          <input type="number" min="0" defaultValue={lead.value_usd || ''} onBlur={(e) => e.target.value && patch({ value_usd: Number(e.target.value) })} className={`${inp} w-36`} data-testid="bf-detail-value" /></label>
      </div>
      <label className="block"><span className="block text-[10px] uppercase tracking-[0.25em] text-zinc-500 mb-1">Notes</span>
        <textarea rows={3} value={notes} onChange={(e) => setNotes(e.target.value)} onBlur={() => notes !== (lead.notes || '') && patch({ notes })} className={`${inp} h-auto py-2`} data-testid="bf-detail-notes" /></label>
      {lead.contact_email && <Replies leadId={lead.lead_id} />}
      <Outreach lead={lead} onChange={onChange} />
    </div>
  );
};
