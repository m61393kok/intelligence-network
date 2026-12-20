import React, { useState } from 'react';
import { toast } from 'sonner';
import { Loader2 } from 'lucide-react';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from '../ui/dialog';
import { call } from '../gm/common';
import { Field, inp } from './Shell';

const EMPTY = { name: '', email: '', company: '', phone: '', message: '', website: '' };

export const QuoteDialog = ({ l }) => {
  const [open, setOpen] = useState(false);
  const [f, setF] = useState(EMPTY);
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    try { await call(`/directory/${l.listing_id}/enquiry`, 'POST', f); toast.success(`Sent — ${l.name} will reply to ${f.email}`, { id: `lead-${l.listing_id}` }); setF(EMPTY); setOpen(false); }
    catch (err) { toast.error(err.message); } finally { setBusy(false); }
  };
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <button type="button" className="mt-4 bg-white text-black h-10 px-5 text-[11px] uppercase tracking-[0.25em] font-semibold" data-testid={`directory-quote-${l.listing_id}`}>Request a quote</button>
      </DialogTrigger>
      <DialogContent className="bg-black text-white border-white/20 max-w-lg" data-testid="directory-quote-dialog">
        <DialogHeader><DialogTitle>Request a quote · {l.name}</DialogTitle></DialogHeader>
        <form onSubmit={submit} className="grid sm:grid-cols-2 gap-3">
          <Field label="Your name"><input required minLength={2} value={f.name} onChange={set('name')} className={inp} data-testid="quote-name" /></Field>
          <Field label="Email"><input required type="email" value={f.email} onChange={set('email')} className={inp} data-testid="quote-email" /></Field>
          <Field label="Company (optional)"><input value={f.company} onChange={set('company')} className={inp} data-testid="quote-company" /></Field>
          <Field label="Phone (optional)"><input value={f.phone} onChange={set('phone')} className={inp} data-testid="quote-phone" /></Field>
          <div className="sm:col-span-2"><Field label="What do you need?"><textarea required minLength={20} maxLength={2000} rows={5} value={f.message} onChange={set('message')} className="w-full bg-black border border-white/20 p-3 text-sm" data-testid="quote-message" /></Field></div>
          <input type="text" tabIndex={-1} autoComplete="off" value={f.website} onChange={set('website')} className="hidden" aria-hidden="true" />
          <p className="sm:col-span-2 text-[11px] text-zinc-500">Your details go straight to {l.name}, who replies to you directly.</p>
          <button type="submit" disabled={busy} className="bg-white text-black h-11 px-6 text-[11px] uppercase tracking-[0.25em] font-semibold sm:w-fit flex items-center gap-2" data-testid="quote-submit">{busy && <Loader2 className="w-4 h-4 animate-spin" />}Send request</button>
        </form>
      </DialogContent>
    </Dialog>
  );
};
